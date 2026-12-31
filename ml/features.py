"""Botanical visual feature extraction and crown/body segmentation for pineapples.

Separates the pineapple fruit body from its leafy crown and surrounding background,
then measures shell color progression (base-to-top golden yellowing), bruised/overripe
browning, crown freshness, and fruitlet eye texture.
"""
from __future__ import annotations

from dataclasses import dataclass
import cv2
import numpy as np
from PIL import Image


FEATURE_NAMES: tuple[str, ...] = (
    "green_ratio",
    "turning_ratio",
    "golden_ratio",
    "amber_ratio",
    "brown_bruise_ratio",
    "base_golden_ratio",
    "mid_golden_ratio",
    "top_golden_ratio",
    "vertical_gradient",
    "crown_green_ratio",
    "crown_dry_ratio",
    "mean_hue_norm",
    "mean_sat_norm",
    "mean_val_norm",
    "eye_texture_energy",
    "maturity_index",
)


@dataclass(frozen=True)
class BotanicalMetrics:
    """Interpretable agricultural metrics extracted from a pineapple fruit crop."""

    yellowing_pct: float
    green_shell_pct: float
    amber_brown_pct: float
    base_golden_pct: float
    mid_golden_pct: float
    top_golden_pct: float
    crown_freshness_pct: float
    eye_texture_score: float
    maturity_index: float
    feature_vector: np.ndarray

    def to_dict(self) -> dict[str, float]:
        """Serialize scalar metrics for API responses and reports."""
        return {
            "yellowing_pct": round(self.yellowing_pct, 1),
            "green_shell_pct": round(self.green_shell_pct, 1),
            "amber_brown_pct": round(self.amber_brown_pct, 1),
            "base_golden_pct": round(self.base_golden_pct, 1),
            "mid_golden_pct": round(self.mid_golden_pct, 1),
            "top_golden_pct": round(self.top_golden_pct, 1),
            "crown_freshness_pct": round(self.crown_freshness_pct, 1),
            "eye_texture_score": round(self.eye_texture_score, 1),
            "maturity_index": round(self.maturity_index, 1),
        }


def _to_rgb_array(image: Image.Image | np.ndarray, size: int = 224) -> np.ndarray:
    """Normalize PIL or BGR/RGB array to resized RGB uint8 array."""
    if isinstance(image, Image.Image):
        rgb = np.asarray(image.convert("RGB"), dtype=np.uint8)
    else:
        arr = np.asarray(image)
        if arr.ndim == 2:
            rgb = cv2.cvtColor(arr, cv2.COLOR_GRAY2RGB)
        elif arr.shape[2] == 4:
            rgb = cv2.cvtColor(arr, cv2.COLOR_RGBA2RGB)
        else:
            rgb = arr.astype(np.uint8, copy=False)
    return cv2.resize(rgb, (size, size), interpolation=cv2.INTER_AREA)


def _foreground_mask(hsv: np.ndarray) -> np.ndarray:
    """Keep fruit-shell pixels while excluding flat white/gray/black backgrounds."""
    sat = hsv[:, :, 1]
    val = hsv[:, :, 2]
    # Exclude clipped white studios (low sat + very bright) and deep black backgrounds
    mask = ((sat >= 28) | ((val >= 40) & (val <= 215))) & (val >= 22)
    # Also suppress pure near-neutral gray walls
    mask = mask & ~((sat < 22) & (val > 170))
    return mask


def _classify_shell_zones(hsv: np.ndarray, mask: np.ndarray) -> dict[str, float]:
    """Compute proportions of green, turning, golden, amber, and brown/bruised shell."""
    valid = mask.astype(bool)
    total = int(valid.sum())
    if total < 25:
        valid = np.ones(hsv.shape[:2], dtype=bool)
        total = valid.size

    h = hsv[:, :, 0][valid]
    s = hsv[:, :, 1][valid]
    v = hsv[:, :, 2][valid]

    green = ((h >= 33) & (h <= 92) & (s >= 30) & (v >= 32)).sum() / total
    turning = ((h >= 24) & (h < 33) & (s >= 40) & (v >= 55)).sum() / total
    golden = ((h >= 15) & (h < 24) & (s >= 50) & (v >= 65)).sum() / total
    amber = ((h >= 8) & (h < 15) & (s >= 55) & (v >= 55)).sum() / total
    brown_bruise = (
        ((h < 18) | (h >= 165))
        & (s >= 22)
        & (v >= 18)
        & (v < 95)
    ).sum() / total

    return {
        "green": float(green),
        "turning": float(turning),
        "golden": float(golden),
        "amber": float(amber),
        "brown": float(brown_bruise),
    }


def extract_botanical_features(image: Image.Image | np.ndarray) -> BotanicalMetrics:
    """Extract crown/body shell maturity features from a pineapple crop."""
    rgb = _to_rgb_array(image, size=224)
    # Mild blur averages dark micro-crevices between pineapple eyes without hiding bruises
    smooth_rgb = cv2.GaussianBlur(rgb, (9, 9), 0)
    hsv_smooth = cv2.cvtColor(smooth_rgb, cv2.COLOR_RGB2HSV)

    # Fruit-body inner region (excludes top crown leaves & outer background edges)
    h_img, w_img = rgb.shape[:2]
    body_y0, body_y1 = int(h_img * 0.28), int(h_img * 0.94)
    body_x0, body_x1 = int(w_img * 0.16), int(w_img * 0.84)

    body_hsv = hsv_smooth[body_y0:body_y1, body_x0:body_x1]
    body_mask = _foreground_mask(body_hsv)
    zones = _classify_shell_zones(body_hsv, body_mask)

    # Vertical bottom-up ripening gradient across the fruit body
    bh = body_hsv.shape[0]
    t1, t2 = max(1, bh // 3), max(2, (2 * bh) // 3)
    top_zones = _classify_shell_zones(body_hsv[:t1], body_mask[:t1])
    mid_zones = _classify_shell_zones(body_hsv[t1:t2], body_mask[t1:t2])
    base_zones = _classify_shell_zones(body_hsv[t2:], body_mask[t2:])

    top_gold = top_zones["golden"] + 0.5 * top_zones["turning"] + 0.7 * top_zones["amber"]
    mid_gold = mid_zones["golden"] + 0.5 * mid_zones["turning"] + 0.7 * mid_zones["amber"]
    base_gold = base_zones["golden"] + 0.5 * base_zones["turning"] + 0.7 * base_zones["amber"]
    vertical_grad = float(base_gold - top_gold)

    # Crown region analysis (upper 26% center band)
    crown_hsv = hsv_smooth[int(h_img * 0.02) : int(h_img * 0.26), int(w_img * 0.20) : int(w_img * 0.80)]
    crown_mask = _foreground_mask(crown_hsv)
    crown_zones = _classify_shell_zones(crown_hsv, crown_mask)
    crown_green = crown_zones["green"]
    crown_dry = crown_zones["brown"] + crown_zones["amber"]

    # Texture energy inside fruit body (fruitlet eye pattern sharpness)
    gray_body = cv2.cvtColor(rgb[body_y0:body_y1, body_x0:body_x1], cv2.COLOR_RGB2GRAY)
    lap = cv2.Laplacian(gray_body, cv2.CV_32F, ksize=3)
    eye_texture = float(np.clip(np.std(lap) / 45.0, 0.0, 1.0))

    # Mean normalized HSV of foreground body
    valid = body_mask if body_mask.sum() >= 25 else np.ones(body_hsv.shape[:2], dtype=bool)
    mean_h = float(body_hsv[:, :, 0][valid].mean() / 179.0)
    mean_s = float(body_hsv[:, :, 1][valid].mean() / 255.0)
    mean_v = float(body_hsv[:, :, 2][valid].mean() / 255.0)

    # Continuous maturity index (0 = very green unripe, 65-85 = optimal harvest, >90 = overripe)
    yellow_equiv = zones["golden"] + 0.55 * zones["turning"] + 0.90 * zones["amber"]
    maturity = float(
        np.clip(
            100.0 * (0.68 * yellow_equiv + 0.20 * base_gold + 0.35 * zones["brown"] - 0.15 * zones["green"] + 0.15),
            0.0,
            100.0,
        )
    )
    crown_freshness = float(
        np.clip(100.0 * (crown_green / max(0.08, crown_green + crown_dry)), 0.0, 100.0)
    )

    vec = np.array(
        [
            zones["green"],
            zones["turning"],
            zones["golden"],
            zones["amber"],
            zones["brown"],
            base_gold,
            mid_gold,
            top_gold,
            vertical_grad,
            crown_green,
            crown_dry,
            mean_h,
            mean_s,
            mean_v,
            eye_texture,
            maturity / 100.0,
        ],
        dtype=np.float32,
    )

    return BotanicalMetrics(
        yellowing_pct=float(np.clip(100.0 * (zones["golden"] + 0.65 * zones["turning"]), 0.0, 100.0)),
        green_shell_pct=float(np.clip(100.0 * zones["green"], 0.0, 100.0)),
        amber_brown_pct=float(np.clip(100.0 * (zones["amber"] + zones["brown"]), 0.0, 100.0)),
        base_golden_pct=float(np.clip(100.0 * base_gold, 0.0, 100.0)),
        mid_golden_pct=float(np.clip(100.0 * mid_gold, 0.0, 100.0)),
        top_golden_pct=float(np.clip(100.0 * top_gold, 0.0, 100.0)),
        crown_freshness_pct=crown_freshness,
        eye_texture_score=float(round(eye_texture * 100.0, 1)),
        maturity_index=maturity,
        feature_vector=vec,
    )
