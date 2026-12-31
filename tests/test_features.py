"""Unit tests for botanical pineapple crown/body segmentation and feature extraction."""
from __future__ import annotations

import numpy as np
from PIL import Image

from ml.features import FEATURE_NAMES, extract_botanical_features


def _make_synthetic_pineapple(
    *,
    crown_rgb: tuple[int, int, int] = (34, 128, 42),
    top_rgb: tuple[int, int, int] = (46, 138, 44),
    mid_rgb: tuple[int, int, int] = (46, 138, 44),
    base_rgb: tuple[int, int, int] = (46, 138, 44),
) -> Image.Image:
    """Create a synthetic pineapple-proportioned RGB image for deterministic testing."""
    arr = np.full((240, 240, 3), 245, dtype=np.uint8)
    # Top crown zone (y: 10..65)
    arr[10:65, 75:165] = crown_rgb
    # Fruit body top/mid/base thirds (y: 68..224)
    arr[68:120, 48:192] = top_rgb
    arr[120:172, 48:192] = mid_rgb
    arr[172:224, 48:192] = base_rgb
    return Image.fromarray(arr, mode="RGB")


def test_feature_vector_dimensions_and_finite() -> None:
    img = _make_synthetic_pineapple()
    bot = extract_botanical_features(img)
    assert bot.feature_vector.shape == (len(FEATURE_NAMES),)
    assert np.all(np.isfinite(bot.feature_vector))
    assert 0.0 <= bot.maturity_index <= 100.0


def test_green_unripe_vs_golden_ripe() -> None:
    unripe = extract_botanical_features(_make_synthetic_pineapple())
    ripe = extract_botanical_features(
        _make_synthetic_pineapple(
            top_rgb=(215, 180, 35),
            mid_rgb=(238, 194, 30),
            base_rgb=(242, 188, 28),
        )
    )
    assert unripe.green_shell_pct > 75.0
    assert unripe.yellowing_pct < 10.0
    assert ripe.yellowing_pct > 75.0
    assert ripe.crown_freshness_pct > 75.0
    assert ripe.maturity_index > unripe.maturity_index + 35.0


def test_bottom_up_turning_gradient() -> None:
    turning = extract_botanical_features(
        _make_synthetic_pineapple(
            top_rgb=(42, 132, 44),
            mid_rgb=(135, 165, 42),
            base_rgb=(235, 188, 30),
        )
    )
    assert turning.base_golden_pct > turning.top_golden_pct + 40.0
    assert turning.mid_golden_pct > turning.top_golden_pct


def test_overripe_amber_brown_detection() -> None:
    overripe = extract_botanical_features(
        _make_synthetic_pineapple(
            crown_rgb=(110, 75, 40),
            top_rgb=(155, 85, 22),
            mid_rgb=(120, 62, 22),
            base_rgb=(85, 44, 18),
        )
    )
    assert overripe.amber_brown_pct > 65.0
    assert overripe.crown_freshness_pct < 25.0


def test_grayscale_and_rgba_inputs_supported() -> None:
    rgba = _make_synthetic_pineapple().convert("RGBA")
    gray = np.zeros((160, 160), dtype=np.uint8)
    assert extract_botanical_features(rgba).feature_vector.shape == (len(FEATURE_NAMES),)
    assert extract_botanical_features(gray).feature_vector.shape == (len(FEATURE_NAMES),)
