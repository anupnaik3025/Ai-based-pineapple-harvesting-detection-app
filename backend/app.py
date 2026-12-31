"""FastAPI backend for AnanasAI — Offline Pineapple Harvest Readiness Detector."""
from __future__ import annotations

import base64
import binascii
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles

from backend.config import (
    ALLOWED_CONTENT_TYPES,
    FRONTEND_DIR,
    MAX_UPLOAD_BYTES,
    SAMPLES_DIR,
    STAGE_ORDER,
)
from backend.database import ScanRepository
from backend.report_generator import build_scan_pdf
from backend.schemas import (
    AnalysisResponse,
    AnalyticsSummary,
    CameraFrameRequest,
    FeedbackRequest,
)
from ml.detector import PineappleHarvestDetector, get_detector

SAMPLE_TITLES: dict[str, str] = {
    "unripe_green_pineapple.jpg": "Unripe Green",
    "almost_ready_pineapple.jpg": "Almost Ready",
    "ready_golden_pineapple.jpg": "Ready Golden",
    "overripe_pineapple.jpg": "Overripe",
    "non_pineapple_banana.jpg": "Banana (Non-Fruit Guard)",
    "non_pineapple_leaf.jpg": "Leaves Only (Guard)",
}


def create_app(
    *,
    repo: ScanRepository | None = None,
    detector: PineappleHarvestDetector | None = None,
) -> FastAPI:
    """Construct configured FastAPI application (supports test injection)."""
    scan_repo = repo or ScanRepository()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.repo = scan_repo
        app.state.detector = detector or get_detector()
        yield

    app = FastAPI(
        title="AnanasAI — Pineapple Harvest Detection API",
        version="1.0.0",
        description="Offline Vision AI API for detecting pineapples and grading harvest readiness.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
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
    ) -> dict[str, Any]:
        det = _get_runtime_detector()
        try:
            result = det.analyze(raw_bytes, source_type=source_type)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Invalid image data: {exc}") from exc

        if save_history:
            scan_id = _get_runtime_repo().save_scan(
                created_at=result["timestamp"],
                source_type=source_type,
                filename=filename,
                payload=result,
            )
            result["scan_id"] = scan_id
        return result

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        det = getattr(app.state, "detector", None)
        return {
            "status": "ok",
            "ai_ready": det is not None,
            "model_info": det.training_metrics if det is not None else {},
        }

    @app.get("/api/samples")
    def list_samples() -> dict[str, Any]:
        if not SAMPLES_DIR.exists():
            return {"samples": []}
        items = []
        for path in sorted(SAMPLES_DIR.glob("*.jpg")):
            items.append(
                {
                    "filename": path.name,
                    "title": SAMPLE_TITLES.get(path.name, path.stem.replace("_", " ").title()),
                    "url": f"/samples/{path.name}",
                }
            )
        return {"samples": items}

    @app.post("/api/analyze/upload", response_model=AnalysisResponse)
    async def analyze_upload(
        file: UploadFile = File(...),
        source_type: str = Form(default="upload"),
        save_history: bool = Form(default=True),
    ) -> dict[str, Any]:
        if file.content_type and file.content_type not in ALLOWED_CONTENT_TYPES:
            raise HTTPException(
                status_code=415,
                detail=f"Unsupported file type '{file.content_type}'. Use JPG, PNG, or WEBP.",
            )
        raw_bytes = await file.read()
        if not raw_bytes:
            raise HTTPException(status_code=400, detail="Uploaded file is empty.")
        if len(raw_bytes) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="Image exceeds 12 MB limit.")

        safe_name = Path(file.filename or "upload.jpg").name
        return _run_and_persist(
            raw_bytes,
            source_type=source_type if source_type in {"upload", "camera", "sample"} else "upload",
            filename=safe_name,
            save_history=save_history,
        )

    @app.post("/api/analyze/camera", response_model=AnalysisResponse)
    def analyze_camera(payload: CameraFrameRequest) -> dict[str, Any]:
        encoded = payload.image_base64.strip()
        if "," in encoded and encoded.startswith("data:"):
            encoded = encoded.split(",", 1)[1]
        try:
            raw_bytes = base64.b64decode(encoded, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise HTTPException(status_code=400, detail="Invalid base64 image payload.") from exc

        if not raw_bytes or len(raw_bytes) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=400, detail="Camera frame size out of bounds.")

        return _run_and_persist(
            raw_bytes,
            source_type="camera",
            filename="camera_frame.jpg",
            save_history=payload.save_history,
        )

    @app.post("/api/analyze/sample/{sample_name}", response_model=AnalysisResponse)
    def analyze_sample(sample_name: str) -> dict[str, Any]:
        safe_name = Path(sample_name).name
        if safe_name != sample_name:
            raise HTTPException(status_code=400, detail="Invalid sample filename.")
        target = (SAMPLES_DIR / safe_name).resolve()
        if not target.is_file() or target.parent != SAMPLES_DIR.resolve():
            raise HTTPException(status_code=404, detail="Sample image not found.")
        return _run_and_persist(
            target.read_bytes(),
            source_type="sample",
            filename=safe_name,
            save_history=True,
        )

    @app.get("/api/history")
    def get_history(limit: int = 30) -> dict[str, Any]:
        return {"scans": _get_runtime_repo().list_scans(limit=limit)}

    @app.get("/api/history/{scan_id}")
    def get_history_item(scan_id: int) -> dict[str, Any]:
        scan = _get_runtime_repo().get_scan(scan_id)
        if not scan:
            raise HTTPException(status_code=404, detail="Scan not found.")
        return scan

    @app.post("/api/history/{scan_id}/feedback")
    def post_feedback(scan_id: int, req: FeedbackRequest) -> dict[str, Any]:
        valid_stages = set(STAGE_ORDER) | {"NOT_PINEAPPLE"}
        if req.verified_stage not in valid_stages:
            raise HTTPException(status_code=400, detail="Invalid stage label.")
        ok = _get_runtime_repo().update_feedback(scan_id, req.verified_stage, req.notes)
        if not ok:
            raise HTTPException(status_code=404, detail="Scan not found.")
        return {"status": "updated", "scan_id": scan_id, "verified_stage": req.verified_stage}

    @app.delete("/api/history/{scan_id}")
    def delete_history_item(scan_id: int) -> dict[str, Any]:
        if not _get_runtime_repo().delete_scan(scan_id):
            raise HTTPException(status_code=404, detail="Scan not found.")
        return {"status": "deleted", "scan_id": scan_id}

    @app.get("/api/history/{scan_id}/report.pdf")
    def download_report(scan_id: int) -> Response:
        scan = _get_runtime_repo().get_scan(scan_id)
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
    def get_analytics() -> dict[str, Any]:
        return _get_runtime_repo().get_analytics()

    if FRONTEND_DIR.exists():
        app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")

    return app


app = create_app()
