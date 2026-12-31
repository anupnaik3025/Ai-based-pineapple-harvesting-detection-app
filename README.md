# AnanasAI — Offline AI Pineapple Harvesting Detection App

An offline, mobile-first web application (PWA) that uses **Computer Vision AI** to detect pineapples from **uploaded photos** or **live camera streams** and grade whether each fruit is **Ready to Harvest**, **Almost Ready**, **Not Ready (Unripe)**, or **Overripe / Past Peak**—with bounding-box localization and automatic non-pineapple rejection.

---

## Key Features

- **Photo Upload & Live Camera Scanning**: Works with drag-and-drop photo uploads, mobile rear camera (`facingMode: environment`), desktop webcams, manual **Capture & Save**, and continuous **Auto-Scan** live framing.
- **100% Offline Vision AI (Zero API Keys Required)**:
  1. **Stage 1 — Pineapple Detection & Non-Pineapple Guard**: `YOLOv8s-Worldv2` proposes fruit bounding boxes, verified by a calibrated **Pineapple Gate** (`MobileCLIP-S1` embeddings + `MobileNetV3-Large` ImageNet-1K pineapple logits) to reject bananas, lemons, oranges, jackfruits, leaves, and backgrounds.
  2. **Stage 2 — 4-Stage Harvest Readiness Grading**: Separates the leafy crown from the fruit body inside each bounding box, extracts vertical bottom-to-top shell yellowing progression, green/golden/amber-brown ratios, crown freshness, and fruitlet eye texture, and fuses them with MobileCLIP ripeness semantics.
- **Visual Bounding-Box HUD & Botanical Breakdown**: Displays color-coded bounding boxes, 4-stage probability bars, bottom-to-top ripening wave charts, harvest window timelines, and storage advice.
- **Scan History, Verification Feedback & PDF Certificates**: Saves inspections to SQLite (`pineapple_scans.db`), lets growers confirm/correct labels, tracks analytics, and exports printable **ReportLab PDF Harvest Inspection Reports**.

---

## Maturity Stages

| Stage | Decision | Visual Shell Indicators | Recommended Action |
| :--- | :--- | :--- | :--- |
| **Not Ready (Unripe)** | `DO_NOT_HARVEST` | Deep green shell (`<10%` yellowing), tight angular eyes | Wait **10–21 days** before harvesting |
| **Almost Ready** | `WAIT_3_TO_7_DAYS` | Yellow color break in lower **15–35%** base, green upper shell | Wait **3–7 days** (or pick early for long-distance shipping) |
| **Ready to Harvest** | `READY` | Golden-yellow across **35–85%** from base upward, flattened eyes, fresh crown | **Harvest today** for peak sweetness & aroma |
| **Overripe / Past Peak** | `HARVEST_IMMEDIATELY_PROCESS` | Deep amber-orange to brownish bruised patches, drying crown | **Pick immediately** for juice or processing |
| **No Pineapple Detected** | `NO_FRUIT` | Non-pineapple object, foliage only, or blank scene | Point camera directly at a pineapple fruit |

---

## Project Structure

```text
pineapple-harvest-ai/
├── backend/
│   ├── app.py                # FastAPI REST endpoints + static PWA serving
│   ├── config.py             # Stage metadata, limits, and filesystem paths
│   ├── database.py           # SQLite history, verification feedback, and analytics
│   ├── report_generator.py   # ReportLab PDF inspection report builder
│   └── schemas.py            # Pydantic request/response contracts
├── ml/
│   ├── download_dataset.py   # Fetches real pineapple & hard-negative datasets (HF)
│   ├── prepare_and_train.py  # Trains/calibrates Pineapple Gate & 4-stage Ripeness Head
│   ├── features.py           # Crown vs. fruit-body segmentation & botanical shell features
│   └── detector.py           # Offline Vision AI inference engine
├── frontend/
│   ├── index.html            # Mobile-first PWA Scanner, History & Ripeness Guide UI
│   ├── css/style.css
│   ├── js/
│   │   ├── api.js
│   │   └── app.js
│   ├── samples/              # Built-in sample photos across all stages + guards
│   ├── manifest.webmanifest
│   └── sw.js
└── tests/
    ├── test_features.py
    ├── test_detector.py
    └── test_api.py
```

---

## Setup & Running Locally

### 1. Clone, Create Virtual Environment & Install Dependencies
```powershell
git clone https://github.com/anupnaik3025/Ai-based-pineapple-harvesting-detection-app.git
cd Ai-based-pineapple-harvesting-detection-app
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 2. (Optional) Re-download Datasets & Re-calibrate Models
Pre-calibrated gate and ripeness classifier artifacts (`ml/models/pineapple_vision_artifacts.joblib`) are included in the repository. On first run, the app automatically downloads and caches the pretrained `YOLOv8s-Worldv2`, `MobileCLIP-S1`, and `MobileNetV3` backbones locally (~380 MB total, one-time). To re-download the training dataset and re-calibrate from scratch:
```powershell
.\venv\Scripts\python.exe -m ml.download_dataset
.\venv\Scripts\python.exe -m ml.prepare_and_train
```

### 3. Start the Web App
On Windows, double-click **`start_app.bat`** or run:
```powershell
.\venv\Scripts\python.exe -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```
Open **`http://127.0.0.1:8000`** in Chrome, Edge, or a mobile browser (note: browsers permit live camera `getUserMedia` on `localhost` / `127.0.0.1` or `https://`).

### 4. Run Automated Tests
```powershell
.\venv\Scripts\python.exe -m pytest -v
```
