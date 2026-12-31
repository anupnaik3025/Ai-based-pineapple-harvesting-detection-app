"""FastAPI backend for PineHarvest — Hardened Farmer Pineapple Harvest & Auth API."""
from __future__ import annotations

import base64
import binascii
import hashlib
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from backend.auth import (
    get_google_client_id,
    issue_session_token,
    verify_google_id_token,
    verify_session_token,
)
from backend.config import (
    ALLOWED_CONTENT_TYPES,
    FRONTEND_DIR,
    MAX_UPLOAD_BYTES,
    PROJECT_ROOT,
    SAMPLES_DIR,
    STAGE_ORDER,
)
from backend.database import ScanRepository
from backend.report_generator import build_scan_pdf
from backend.schemas import (
    AnalysisResponse,
    AnalyticsSummary,
    AuthResponse,
    CameraFrameRequest,
    FarmerLoginRequest,
    FarmerProfileUpdate,
    FeedbackRequest,
    GoogleAuthRequest,
)
from backend.security import (
    SecurityMiddleware,
    sanitize_text,
    validate_safe_image_bytes,
)
from ml.detector import PineappleHarvestDetector, get_detector

APK_OUTPUT_PATH = PROJECT_ROOT / "releases" / "PineHarvest.apk"


def _resolve_user_uid(authorization: str | None) -> str | None:
    if not authorization:
        return None
    parts = authorization.strip().split(" ", 1)
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return verify_session_token(parts[1].strip())
    return None


def create_app(
    *,
    repo: ScanRepository | None = None,
    detector: PineappleHarvestDetector | None = None,
) -> FastAPI:
    """Construct configured FastAPI application with security middleware and strict user scoping."""
    scan_repo = repo or ScanRepository()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.repo = scan_repo
        app.state.detector = detector or get_detector()
        yield

    app = FastAPI(
        title="PineHarvest — Farmer Pineapple Harvest Detection API",
        version="2.1.0",
        description="Hardened Offline Vision AI & Farmer Account API for grading pineapple harvest readiness.",
        lifespan=lifespan,
    )

    allowed_origins_env = os.environ.get("ALLOWED_ORIGINS", "").strip()
    allowed_origins = (
        [o.strip() for o in allowed_origins_env.split(",") if o.strip()]
        if allowed_origins_env
        else ["http://127.0.0.1:8000", "http://localhost:8000"]
    )
    origin_regex = (
        None
        if allowed_origins_env
        else r"^https?://(127\.0\.0\.1|localhost|10\.\d+\.\d+\.\d+|192\.168\.\d+\.\d+|172\.(1[6-9]|2\d|3[0-1])\.\d+\.\d+)(:\d+)?$|^https://[a-zA-Z0-9.-]+\.(hf\.space|onrender\.com|up\.railway\.app)$"
    )

    app.add_middleware(SecurityMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_origin_regex=origin_regex,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )

    def _get_runtime_detector() -> PineappleHarvestDetector:
        det = getattr(app.state, "detector", None)
        if det is None:
            det = detector or get_detector()
            app.state.detector = det
        return det

    def _get_runtime_repo() -> ScanRepository:
        r = getattr(app.state, "repo", None)
        if r is None:
            r = scan_repo
            app.state.repo = r
        return r

    def _run_and_persist(
        raw_bytes: bytes,
        *,
        source_type: str,
        filename: str,
        save_history: bool,
        user_uid: str,
        field_block: str,
    ) -> dict[str, Any]:
        clean_bytes = validate_safe_image_bytes(raw_bytes, max_bytes=MAX_UPLOAD_BYTES)
        clean_block = sanitize_text(field_block, max_len=60, default="Main Field")
        clean_file = sanitize_text(Path(filename).name, max_len=80, default="upload.jpg")
        det = _get_runtime_detector()
        try:
            result = det.analyze(clean_bytes, source_type=source_type)
        except Exception as exc:
            raise HTTPException(status_code=400, detail="Could not inspect image.") from exc

        result["field_block"] = clean_block
        if save_history:
            scan_id = _get_runtime_repo().save_scan(
                created_at=result["timestamp"],
                source_type=source_type,
                filename=clean_file,
                payload=result,
                user_uid=user_uid,
                field_block=clean_block,
            )
            result["scan_id"] = scan_id
        return result

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        det = getattr(app.state, "detector", None)
        g_id = get_google_client_id()
        return {
            "status": "ok",
            "ai_ready": det is not None,
            "google_oauth_configured": bool(g_id),
            "google_client_id": g_id,
            "apk_available": APK_OUTPUT_PATH.is_file(),
            "model_info": det.training_metrics if det is not None else {},
        }

    @app.get("/api/download/PineHarvest.apk")
    def download_apk() -> FileResponse:
        if not APK_OUTPUT_PATH.is_file():
            raise HTTPException(status_code=404, detail="Android APK package not built yet.")
        return FileResponse(
            path=str(APK_OUTPUT_PATH),
            media_type="application/vnd.android.package-archive",
            filename="PineHarvest.apk",
        )

    # --- Farmer Accounts & Google Account Linking ---

    @app.post("/api/auth/farmer", response_model=AuthResponse)
    def login_farmer(req: FarmerLoginRequest) -> dict[str, Any]:
        name = sanitize_text(req.display_name, max_len=80)
        farm = sanitize_text(req.farm_name, max_len=100, default="My Pineapple Farm")
        email = sanitize_text(req.email, max_len=120)
        if len(name) < 2:
            raise HTTPException(status_code=400, detail="Farmer name must be at least 2 characters.")
        key = (email.lower() or name.lower()).encode("utf-8")
        uid = "farmer_" + hashlib.sha256(key).hexdigest()[:16]
        user = _get_runtime_repo().upsert_user(
            user_uid=uid,
            display_name=name,
            email=email,
            farm_name=farm,
            auth_provider="farmer_local",
        )
        return {"token": issue_session_token(uid), "user": user}

    @app.post("/api/auth/google", response_model=AuthResponse)
    def login_google(req: GoogleAuthRequest) -> dict[str, Any]:
        try:
            g_info = verify_google_id_token(req.id_token)
        except ValueError as exc:
            raise HTTPException(status_code=401, detail=str(exc)) from exc

        farm = sanitize_text(req.farm_name, max_len=100, default="My Pineapple Farm")
        user = _get_runtime_repo().upsert_user(
            user_uid=g_info["user_uid"],
            display_name=sanitize_text(g_info["display_name"], max_len=80, default="Farmer"),
            email=sanitize_text(g_info["email"], max_len=120),
            farm_name=farm,
            avatar_url=g_info["avatar_url"],
            auth_provider="google",
        )
        return {"token": issue_session_token(g_info["user_uid"]), "user": user}

    @app.get("/api/auth/me")
    def get_current_user(authorization: str | None = Header(default=None)) -> dict[str, Any]:
        uid = _resolve_user_uid(authorization)
        if not uid:
            raise HTTPException(status_code=401, detail="Authentication required.")
        user = _get_runtime_repo().get_user(uid)
        if not user:
            raise HTTPException(status_code=404, detail="Farmer account not found.")
        return {"user": user}

    @app.put("/api/auth/me")
    def update_current_user(
        req: FarmerProfileUpdate,
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        uid = _resolve_user_uid(authorization)
        if not uid:
            raise HTTPException(status_code=401, detail="Authentication required.")
        existing = _get_runtime_repo().get_user(uid)
        if not existing:
            raise HTTPException(status_code=404, detail="Farmer account not found.")
        user = _get_runtime_repo().upsert_user(
            user_uid=uid,
            display_name=sanitize_text(req.display_name, max_len=80, default=existing["display_name"]),
            email=sanitize_text(req.email, max_len=120) or existing["email"],
            farm_name=sanitize_text(req.farm_name, max_len=100, default=existing["farm_name"]),
            avatar_url=existing["avatar_url"],
            auth_provider=existing["auth_provider"],
        )
        return {"user": user}

    # --- Detection & Strictly User-Scoped Field Logs ---

    @app.get("/api/samples")
    def list_samples() -> dict[str, Any]:
        if not SAMPLES_DIR.exists():
            return {"samples": []}
        items = [
            {
                "filename": path.name,
                "title": path.stem.replace("_", " ").title(),
                "url": f"/samples/{path.name}",
            }
            for path in sorted(SAMPLES_DIR.glob("*.jpg"))
        ]
        return {"samples": items}

    @app.post("/api/analyze/upload", response_model=AnalysisResponse)
    async def analyze_upload(
        file: UploadFile = File(...),
        source_type: str = Form(default="upload"),
        field_block: str = Form(default="Main Field"),
        save_history: bool = Form(default=True),
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        if file.content_type and file.content_type not in ALLOWED_CONTENT_TYPES:
            raise HTTPException(
                status_code=415,
                detail=f"Unsupported file type '{file.content_type}'. Use JPG, PNG, or WEBP.",
            )
        raw_bytes = await file.read()
        uid = _resolve_user_uid(authorization) or "guest"
        return _run_and_persist(
            raw_bytes,
            source_type=source_type if source_type in {"upload", "camera", "sample"} else "upload",
            filename=file.filename or "upload.jpg",
            save_history=save_history,
            user_uid=uid,
            field_block=field_block,
        )

    @app.post("/api/analyze/camera", response_model=AnalysisResponse)
    def analyze_camera(
        payload: CameraFrameRequest,
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        encoded = payload.image_base64.strip()
        if "," in encoded and encoded.startswith("data:"):
            encoded = encoded.split(",", 1)[1]
        try:
            raw_bytes = base64.b64decode(encoded, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise HTTPException(status_code=400, detail="Invalid base64 image payload.") from exc

        uid = _resolve_user_uid(authorization) or "guest"
        return _run_and_persist(
            raw_bytes,
            source_type="camera",
            filename="camera_frame.jpg",
            save_history=payload.save_history,
            user_uid=uid,
            field_block=payload.field_block,
        )

    @app.post("/api/analyze/sample/{sample_name}", response_model=AnalysisResponse)
    def analyze_sample(
        sample_name: str,
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        safe_name = Path(sample_name).name
        if safe_name != sample_name:
            raise HTTPException(status_code=400, detail="Invalid sample filename.")
        target = (SAMPLES_DIR / safe_name).resolve()
        if not target.is_file() or target.parent != SAMPLES_DIR.resolve():
            raise HTTPException(status_code=404, detail="Sample image not found.")
        uid = _resolve_user_uid(authorization) or "guest"
        return _run_and_persist(
            target.read_bytes(),
            source_type="sample",
            filename=safe_name,
            save_history=True,
            user_uid=uid,
            field_block="Main Field",
        )

    @app.get("/api/history")
    def get_history(limit: int = 30, authorization: str | None = Header(default=None)) -> dict[str, Any]:
        uid = _resolve_user_uid(authorization) or "guest"
        return {"scans": _get_runtime_repo().list_scans(limit=limit, user_uid=uid)}

    @app.get("/api/history/{scan_id}")
    def get_history_item(scan_id: int, authorization: str | None = Header(default=None)) -> dict[str, Any]:
        uid = _resolve_user_uid(authorization) or "guest"
        scan = _get_runtime_repo().get_scan(scan_id, user_uid=uid)
        if not scan:
            raise HTTPException(status_code=404, detail="Scan not found.")
        return scan

    @app.post("/api/history/{scan_id}/feedback")
    def post_feedback(
        scan_id: int,
        req: FeedbackRequest,
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        valid_stages = set(STAGE_ORDER) | {"NOT_PINEAPPLE"}
        if req.verified_stage not in valid_stages:
            raise HTTPException(status_code=400, detail="Invalid stage label.")
        uid = _resolve_user_uid(authorization) or "guest"
        clean_notes = sanitize_text(req.notes, max_len=300)
        ok = _get_runtime_repo().update_feedback(scan_id, req.verified_stage, clean_notes, user_uid=uid)
        if not ok:
            raise HTTPException(status_code=404, detail="Scan not found.")
        return {"status": "updated", "scan_id": scan_id, "verified_stage": req.verified_stage}

    @app.delete("/api/history/{scan_id}")
    def delete_history_item(scan_id: int, authorization: str | None = Header(default=None)) -> dict[str, Any]:
        uid = _resolve_user_uid(authorization) or "guest"
        if not _get_runtime_repo().delete_scan(scan_id, user_uid=uid):
            raise HTTPException(status_code=404, detail="Scan not found.")
        return {"status": "deleted", "scan_id": scan_id}

    @app.get("/api/history/{scan_id}/report.pdf")
    def download_report(scan_id: int, authorization: str | None = Header(default=None)) -> Response:
        uid = _resolve_user_uid(authorization) or "guest"
        scan = _get_runtime_repo().get_scan(scan_id, user_uid=uid)
        if not scan:
            raise HTTPException(status_code=404, detail="Scan not found.")
        pdf_bytes = build_scan_pdf(scan)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="pineapple_scan_{scan_id}.pdf"'
            },
        )

    @app.get("/api/analytics", response_model=AnalyticsSummary)
    def get_analytics(authorization: str | None = Header(default=None)) -> dict[str, Any]:
        uid = _resolve_user_uid(authorization) or "guest"
        return _get_runtime_repo().get_analytics(user_uid=uid)

    if FRONTEND_DIR.exists():
        app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")

    return app


app = create_app()
