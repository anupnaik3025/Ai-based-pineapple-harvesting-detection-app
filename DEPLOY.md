# Hosting PineHarvest Permanently

PineHarvest supports two permanent hosting modes:

---

## 1. Permanent Local Background Server on This Windows PC

The `server\run_permanent_server.py` supervisor runs `uvicorn` continuously on `0.0.0.0:8000` with rotating logs (`logs\server.log`) and automatic crash-recovery restarts.

- **PC Website (Camera + Photo Upload)**: `http://127.0.0.1:8000`
- **Same Wi-Fi Phone Access (Photo Upload + APK Download)**: `http://<YOUR-PC-IP>:8000`
- **Controls**:
  - Start detached background server & open browser: double-click `start_app.bat` (or `server\start_server.bat`)
  - Enable auto-start on Windows sign-in + start now: run `server\install_permanent_server.bat`
  - Check live status & LAN URL: `server\status_server.bat`
  - Stop background server: `server\stop_server.bat`
  - Logs: `logs\server.log`

---

## 2. Free 24/7 Public Cloud Website (`https://...`) via Hugging Face Spaces (16 GB RAM Free)

Because PineHarvest runs full PyTorch Vision AI (`YOLOv8s-Worldv2 + MobileCLIP-S1 + MobileNetV3`), **Hugging Face Spaces (Docker SDK, CPU Basic — 16 GB RAM free)** is the best free 24/7 cloud host:

1. Go to [huggingface.co/new-space](https://huggingface.co/new-space) and sign in.
2. Name the space (e.g. `pineharvest-ai`), choose **Docker** as the Space SDK, and pick **CPU basic · 16 GB RAM (Free)**.
3. In the Space's **Files** tab (or via `git push`), add this project from your GitHub repo (`https://github.com/anupnaik3025/Ai-based-pineapple-harvesting-detection-app.git`).
4. Ensure the Space's `README.md` starts with:
   ```yaml
   ---
   title: PineHarvest AI
   sdk: docker
   app_port: 7860
   ---
   ```
5. (Optional) Add `GOOGLE_CLIENT_ID` and `APP_AUTH_SECRET` under **Settings -> Variables and secrets** to enable Google One-Tap Sign-In on the public website.
6. Your website (including live phone HTTPS camera scanning and `Get Android App` APK download) will stay permanently online at `https://<your-username>-pineharvest-ai.hf.space`.

---

## 3. Alternative Cloud Deploy: Render (`render.yaml`)

1. Sign in at [render.com](https://render.com) -> **New +** -> **Blueprint**.
2. Connect `https://github.com/anupnaik3025/Ai-based-pineapple-harvesting-detection-app`.
3. Render automatically reads `render.yaml` + `Dockerfile` and mounts `/app/data` so farmer accounts and scan history persist across deployments.
