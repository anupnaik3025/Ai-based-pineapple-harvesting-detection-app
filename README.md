# PineHarvest — AI Pineapple Harvesting Detection Mobile App

<p align="center">
  <img src="frontend/assets/app_logo.png" alt="PineHarvest App Logo" width="128" />
</p>

**PineHarvest** is a farmer-first **Native Android Mobile Application** (Kotlin + Jetpack Compose + CameraX + On-Device ONNX AI) paired with a hardened **Python FastAPI Companion Backend**. Farmers can point their phone camera at a pineapple or choose a gallery photo—completely offline in the field—to check whether the fruit is **Ready to Harvest** (`PICK TODAY`), **Almost Ready** (`WAIT 3–7 DAYS`), **Not Ready Yet** (`WAIT 10–21 DAYS`), or **Overripe** (`PICK FOR JUICE NOW`).

---

## Download Android APK

- **Direct Mobile APK**: [`releases/PineHarvest.apk`](releases/PineHarvest.apk)
  - Installs on Android 8.0+ (`minSdk 26`).
  - Bundles the offline Vision AI model (`pineapple_mobile.onnx`) directly inside the APK so field scanning works with **zero internet connection**.
  - On first install, allow *Install unknown apps* if installing outside Play Store.

---

## Mobile App Screenshots

| Splash Entry Screen | Farmer & Google Account | Harvest Decision Sheet |
| :---: | :---: | :---: |
| ![Splash Screen](docs/screenshots/01_splash_loading.png) | ![Account Onboarding](docs/screenshots/02_account_onboarding.png) | ![Harvest Verdict](docs/screenshots/03_harvest_result_sheet.png) |

| Field Harvest Log | Account, Security & Guide |
| :---: | :---: |
| ![Field Log](docs/screenshots/04_field_harvest_log.png) | ![Account & Field Guide](docs/screenshots/05_account_and_guide.png) |

---

## Farmer-First Features

- **Offline On-Device Vision AI (`pineapple_mobile.onnx` + `BotanicalShellAnalyzer`)**:
  - Trained with fruit-cropped + field-background samples on `MobileNetV3-Large` distilled from our `YOLOv8s-Worldv2 + MobileCLIP-S1` detector.
  - Built-in **Non-Pineapple Guard** rejects leaves, bananas, other fruits, and blank frames so farmers never get false harvest verdicts.
  - Fuses neural ripeness probabilities with fruit-body vs. crown HSV maturity metrics (base-to-top shell yellowing & crown freshness).
- **Native Mobile CameraX Field Scanner**:
  - Live camera viewfinder with centered pineapple framing guide, **Flashlight / Torch toggle** for shaded canopies, **Gallery photo picker**, and one-tap **Share** via WhatsApp/SMS.
- **Animated Entry Splash Theme**: Custom PineHarvest emblem splash screen while offline AI and farmer session load.
- **Farmer Account & Google Account Linking**:
  - Per-user accounts via **Google Sign-In** (Android Credential Manager / Google Identity Services) or local **Farmer Profile** so every farmer maintains their own private field history.
  - To enable live Google OAuth one-tap sign-in, set `GOOGLE_WEB_CLIENT_ID` in `android-app/app/build.gradle.kts` and `GOOGLE_CLIENT_ID` in the backend environment.
- **Security & Data Protection**:
  - **Mobile App**: Hardware-backed **Android Keystore `AES-256-GCM`** encryption (`SecurityVault`) for account tokens & emails, `android:allowBackup="false"`, strict `network_security_config.xml` (cleartext HTTP blocked on public networks), and R8 ProGuard code shrinking/obfuscation.
  - **Backend API**: Per-IP sliding-window rate limiting (`429`), strict per-user SQLite scan & PDF isolation, magic-byte & decompression-bomb image validation (`25 MP` cap) with EXIF metadata stripping, HTML/XML escaping, and strict CSP/security headers.

---

## Project Structure

```text
pineapple-harvest-ai/
├── android-app/               # Native Kotlin + Jetpack Compose + CameraX + ONNX Android app
│   └── app/src/main/
│       ├── assets/pineapple_mobile.onnx
│       └── kotlin/com/pineharvest/farmer/
│           ├── auth/          # Google Credential Manager + Farmer Auth
│           ├── data/          # Local per-user SQLite FarmerStore
│           ├── ml/            # ONNX Runtime + BotanicalShellAnalyzer
│           ├── model/         # HarvestStage & Farmer models
│           ├── security/      # Android Keystore AES-256-GCM SecurityVault
│           └── ui/screens/    # Splash, Onboarding, CameraX Scan, Field Log, Account & Guide
├── backend/                   # Hardened FastAPI server, SQLite user/scan store & PDF reports
├── frontend/                  # Farmer-friendly web companion (PWA) with APK download
├── ml/                        # Dataset downloader, Vision AI pipeline & mobile ONNX exporter
├── releases/PineHarvest.apk   # Signed installable Android APK
├── docs/screenshots/          # Mobile app UI screenshots
└── tests/                     # Python backend & AI test suite
```

---

## Build & Run Locally

### Run Permanent Local Server & Tests
```powershell
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe -m pytest -v
.\venv\Scripts\python.exe server\manage_server.py install
```
See [DEPLOY.md](DEPLOY.md) for 24/7 public cloud deployment on Hugging Face Spaces (16 GB RAM free Docker) or Render (`render.yaml`).

### Build & Test Native Android App
```powershell
cd android-app
.\gradlew.bat testDebugUnitTest assembleDebug
```
