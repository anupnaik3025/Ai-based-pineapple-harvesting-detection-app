"""Configuration and agricultural harvest stage definitions."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_STORAGE_DIR = Path(os.environ.get("PINEHARVEST_DATA_DIR", str(PROJECT_ROOT))).resolve()
ML_DIR = PROJECT_ROOT / "ml"
MODELS_DIR = ML_DIR / "models"
DATA_DIR = ML_DIR / "data"
FRONTEND_DIR = PROJECT_ROOT / "frontend"
SAMPLES_DIR = FRONTEND_DIR / "samples"
DB_PATH = DATA_STORAGE_DIR / "pineapple_scans.db"

MAX_UPLOAD_BYTES = 12 * 1024 * 1024  # 12 MB max image upload
ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp", "image/bmp"}

# Ripeness class identifiers (ordered by progression)
STAGE_ORDER: tuple[str, ...] = (
    "UNRIPE",
    "ALMOST_READY",
    "READY_TO_HARVEST",
    "OVERRIPE",
)

STAGE_METADATA: dict[str, dict[str, Any]] = {
    "READY_TO_HARVEST": {
        "label": "Ready to Harvest",
        "harvest_decision": "READY",
        "is_harvestable": True,
        "badge_tone": "ready",
        "harvest_window": "Harvest today (peak sweetness & aroma)",
        "storage_guidance": "Best consumed fresh within 4-6 days at room temperature or 7-10 days chilled.",
        "visual_indicators": "Golden-yellow coloration covering 35-85% of the fruit body from base upward, flattened fruitlet eyes, and healthy green crown.",
    },
    "ALMOST_READY": {
        "label": "Almost Ready",
        "harvest_decision": "WAIT_3_TO_7_DAYS",
        "is_harvestable": False,
        "badge_tone": "almost",
        "harvest_window": "Wait 3-7 days (or harvest now only for long-distance shipping)",
        "storage_guidance": "Base is turning golden while upper shell remains green; sugar accumulation is still increasing on the plant.",
        "visual_indicators": "Color break visible at the lower 15-35% base of the fruit shell with green upper fruitlets.",
    },
    "UNRIPE": {
        "label": "Not Ready (Unripe)",
        "harvest_decision": "DO_NOT_HARVEST",
        "is_harvestable": False,
        "badge_tone": "unripe",
        "harvest_window": "Wait 10-21 days before re-checking",
        "storage_guidance": "Do not harvest yet. Pineapples do not gain significant sweetness once detached from the mother plant.",
        "visual_indicators": "Predominantly deep green shell across the fruit body with tight, angular fruitlet eyes.",
    },
    "OVERRIPE": {
        "label": "Overripe / Past Peak",
        "harvest_decision": "HARVEST_IMMEDIATELY_PROCESS",
        "is_harvestable": True,
        "badge_tone": "overripe",
        "harvest_window": "Pick immediately for juice/processing; past optimal retail export",
        "storage_guidance": "Use or process within 24-48 hours. Inspect for soft spots or fermentation aroma.",
        "visual_indicators": "Deep amber-orange to dark brownish patches, darkened recessed eyes, or drying crown leaves.",
    },
    "NOT_PINEAPPLE": {
        "label": "No Pineapple Detected",
        "harvest_decision": "NO_FRUIT",
        "is_harvestable": False,
        "badge_tone": "none",
        "harvest_window": "Point camera directly at a pineapple fruit",
        "storage_guidance": "Ensure the fruit body is clearly visible and well-lit without heavy foliage obstruction.",
        "visual_indicators": "No pineapple fruit confirmed in the frame by the Vision AI detector.",
    },
}
