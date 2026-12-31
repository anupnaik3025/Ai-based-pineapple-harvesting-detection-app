"""Windows permanent server controller, diagnostics, and user-level Startup installer."""
from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SERVER_RUNNER = PROJECT_ROOT / "server" / "run_permanent_server.py"
PID_FILE = PROJECT_ROOT / "logs" / "server.pid"
RUN_REG_KEY = r"HKCU\Software\Microsoft\Windows\CurrentVersion\Run"
RUN_REG_VALUE = "PineHarvestPermanentServer"


def get_lan_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"


def is_healthy(port: int = 8000) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=2.5) as resp:
            return resp.status == 200
    except Exception:
        return False


def register_user_startup(exec_path: str) -> bool:
    """Register auto-start on Windows login under the current user's Run key (no admin needed)."""
    if os.name != "nt":
        return False
    cmd_val = f'"{exec_path}" "{SERVER_RUNNER}"'
    res = subprocess.run(
        ["reg", "add", RUN_REG_KEY, "/v", RUN_REG_VALUE, "/t", "REG_SZ", "/d", cmd_val, "/f"],
        capture_output=True,
        text=True,
    )
    return res.returncode == 0


def unregister_user_startup() -> None:
    if os.name == "nt":
        subprocess.run(
            ["reg", "delete", RUN_REG_KEY, "/v", RUN_REG_VALUE, "/f"],
            capture_output=True,
        )


def stop_server() -> None:
    if PID_FILE.is_file():
        for raw_pid in PID_FILE.read_text(encoding="utf-8").strip().split(","):
            if raw_pid.strip().isdigit():
                pid = int(raw_pid.strip())
                if os.name == "nt":
                    subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True)
                else:
                    try:
                        os.kill(pid, 15)
                    except OSError:
                        pass
        try:
            PID_FILE.unlink()
        except OSError:
            pass
    print("PineHarvest permanent server stopped.")


def start_detached(register_startup: bool = False) -> bool:
    pythonw = Path(sys.executable).resolve().parent / "pythonw.exe"
    exec_path = str(pythonw if pythonw.exists() else Path(sys.executable))

    if register_startup:
        if register_user_startup(exec_path):
            print("Enabled automatic start on Windows sign-in (HKCU Run).")
        else:
            print("Note: Could not update HKCU Run key; you can add start_app.bat to shell:startup.")

    if not is_healthy(8000):
        creation_flags = (
            subprocess.CREATE_NO_WINDOW | subprocess.DETACHED_PROCESS
            if os.name == "nt"
            else 0
        )
        subprocess.Popen(
            [exec_path, str(SERVER_RUNNER)],
            cwd=str(PROJECT_ROOT),
            creationflags=creation_flags,
        )

    for _ in range(35):
        if is_healthy(8000):
            lan_ip = get_lan_ip()
            print("PineHarvest Permanent Server is LIVE!")
            print("  PC Website (Camera + Upload): http://127.0.0.1:8000")
            print(f"  Phone / Wi-Fi LAN Website:    http://{lan_ip}:8000")
            print(f"  Direct APK Download:          http://{lan_ip}:8000/api/download/PineHarvest.apk")
            return True
        time.sleep(1.5)

    print("Server is warming up in background; check logs/server.log.")
    return False


if __name__ == "__main__":
    action = sys.argv[1].lower() if len(sys.argv) > 1 else "start"
    if action == "stop":
        stop_server()
    elif action == "uninstall":
        unregister_user_startup()
        stop_server()
    elif action == "install":
        start_detached(register_startup=True)
    elif action == "status":
        print("Status:", "RUNNING & HEALTHY" if is_healthy(8000) else "OFFLINE")
        if is_healthy(8000):
            lan_ip = get_lan_ip()
            print("Local URL:", "http://127.0.0.1:8000")
            print("Wi-Fi LAN URL:", f"http://{lan_ip}:8000")
    else:
        start_detached(register_startup=False)
