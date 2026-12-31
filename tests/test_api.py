"""End-to-end API integration tests for FastAPI backend, SQLite history, and PDF reports."""
from __future__ import annotations

import base64
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app import create_app
from backend.config import SAMPLES_DIR
from backend.database import ScanRepository
from ml.detector import get_detector


@pytest.fixture()
def client(tmp_path: Path):
    repo = ScanRepository(db_path=tmp_path / "test_scans.db")
    detector = get_detector()
    app = create_app(repo=repo, detector=detector)
    with TestClient(app) as tc:
        yield tc


def test_health_and_samples(client: TestClient) -> None:
    health = client.get("/api/health")
    assert health.status_code == 200
    body = health.json()
    assert body["status"] == "ok"
    assert body["ai_ready"] is True

    samples = client.get("/api/samples")
    assert samples.status_code == 200
    items = samples.json()["samples"]
    assert len(items) >= 4


def test_upload_camera_history_feedback_and_pdf(client: TestClient) -> None:
    sample_path = SAMPLES_DIR / "ready_golden_pineapple.jpg"
    if not sample_path.exists():
        pytest.skip("Sample missing")
    img_bytes = sample_path.read_bytes()

    # 1. File upload scan
    up_res = client.post(
        "/api/analyze/upload",
        files={"file": ("field_pineapple.jpg", img_bytes, "image/jpeg")},
        data={"source_type": "upload", "save_history": "true"},
    )
    assert up_res.status_code == 200
    up_data = up_res.json()
    assert up_data["pineapple_detected"] is True
    assert up_data["overall_stage_code"] == "READY_TO_HARVEST"
    scan_id = up_data["scan_id"]
    assert isinstance(scan_id, int)

    # 2. Live camera frame (base64 data URL)
    b64 = "data:image/jpeg;base64," + base64.b64encode(img_bytes).decode("ascii")
    cam_res = client.post(
        "/api/analyze/camera",
        json={"image_base64": b64, "source_type": "camera", "save_history": False},
    )
    assert cam_res.status_code == 200
    cam_data = cam_res.json()
    assert cam_data["pineapple_detected"] is True
    assert cam_data["scan_id"] is None

    # 3. History & verification feedback
    hist = client.get("/api/history")
    assert hist.status_code == 200
    assert len(hist.json()["scans"]) == 1

    fb = client.post(
        f"/api/history/{scan_id}/feedback",
        json={"verified_stage": "READY_TO_HARVEST", "notes": "Sweet & aromatic"},
    )
    assert fb.status_code == 200

    # 4. PDF inspection report download
    pdf = client.get(f"/api/history/{scan_id}/report.pdf")
    assert pdf.status_code == 200
    assert pdf.headers["content-type"].startswith("application/pdf")
    assert pdf.content.startswith(b"%PDF")

    # 5. Analytics summary
    stats = client.get("/api/analytics")
    assert stats.status_code == 200
    assert stats.json()["total_scans"] == 1
    assert stats.json()["ready_to_harvest_total"] >= 1

    # 6. Delete scan
    deleted = client.delete(f"/api/history/{scan_id}")
    assert deleted.status_code == 200
    assert client.get(f"/api/history/{scan_id}").status_code == 404


def test_validation_and_security_guards(client: TestClient) -> None:
    bad_mime = client.post(
        "/api/analyze/upload",
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert bad_mime.status_code == 415

    bad_cam = client.post(
        "/api/analyze/camera",
        json={"image_base64": "not-valid-base64-string-at-all-12345"},
    )
    assert bad_cam.status_code == 400

    traversal_slash = client.post("/api/analyze/sample/..%2Fbackend%2Fapp.py")
    assert traversal_slash.status_code in (400, 404, 405)

    traversal_backslash = client.post("/api/analyze/sample/..\\backend\\app.py")
    assert traversal_backslash.status_code in (400, 404)
