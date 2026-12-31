"""Integration tests for the offline Vision AI PineappleHarvestDetector."""
from __future__ import annotations

import io
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from backend.config import SAMPLES_DIR, STAGE_ORDER
from ml.detector import get_detector


@pytest.fixture(scope="module")
def detector():
    return get_detector()


def test_detector_sample_pineapples_detected(detector) -> None:
    expected = {
        "unripe_green_pineapple.jpg": "UNRIPE",
        "almost_ready_pineapple.jpg": "ALMOST_READY",
        "ready_golden_pineapple.jpg": "READY_TO_HARVEST",
        "overripe_pineapple.jpg": "OVERRIPE",
    }
    for fname, expected_stage in expected.items():
        path = SAMPLES_DIR / fname
        if not path.exists():
            pytest.skip(f"Sample {fname} not yet generated")
        res = detector.analyze(path, source_type="sample")
        assert res["pineapple_detected"] is True, f"Failed to detect pineapple in {fname}"
        assert res["pineapple_count"] >= 1
        assert res["overall_stage_code"] == expected_stage
        det = res["detections"][0]
        assert 0.0 <= det["bbox"]["x1"] < det["bbox"]["x2"] <= 1.0
        assert 0.0 <= det["bbox"]["y1"] < det["bbox"]["y2"] <= 1.0
        assert abs(sum(det["stage_probabilities"].values()) - 1.0) < 0.02
        assert set(det["stage_probabilities"].keys()) == set(STAGE_ORDER)


def test_detector_rejects_non_pineapples(detector) -> None:
    for fname in ("non_pineapple_banana.jpg", "non_pineapple_leaf.jpg"):
        path = SAMPLES_DIR / fname
        if not path.exists():
            pytest.skip(f"Negative sample {fname} not yet generated")
        res = detector.analyze(path, source_type="sample")
        assert res["pineapple_detected"] is False, f"False positive on {fname}"
        assert res["pineapple_count"] == 0
        assert res["overall_stage_code"] == "NOT_PINEAPPLE"

    # Blank white frame should also be rejected cleanly
    blank = Image.fromarray(np.full((320, 320, 3), 240, dtype=np.uint8))
    blank_res = detector.analyze(blank, source_type="camera")
    assert blank_res["pineapple_detected"] is False
    assert blank_res["overall_stage_code"] == "NOT_PINEAPPLE"


def test_detector_handles_exif_transposed_bytes(detector) -> None:
    sample = SAMPLES_DIR / "ready_golden_pineapple.jpg"
    if not sample.exists():
        pytest.skip("Ready sample missing")
    img = Image.open(sample).convert("RGB")
    exif = Image.Exif()
    exif[274] = 6  # Rotate 90 CW EXIF orientation tag
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif)
    res = detector.analyze(buf.getvalue(), source_type="upload")
    assert res["pineapple_detected"] is True
    assert res["image_width"] > 0 and res["image_height"] > 0
