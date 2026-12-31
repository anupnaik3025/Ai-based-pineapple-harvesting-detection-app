"""Permanent self-healing background server supervisor for PineHarvest.

Runs FastAPI + Uvicorn continuously on 0.0.0.0:<PORT> (default 8000), loads
optional `.env` configuration, prevents duplicate bindings, records PID in
`logs/server.pid`, writes rotating logs to `logs/server.log`, and automatically
restarts Uvicorn if an unexpected exit occurs.
"""
from __future__ import annotations

import os
import signal
import socket
import subprocess
import sys
import time
import urllib.request
from logging.handlers import RotatingFileHandler
import logging
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
LOGS_DIR = PROJECT_ROOT / "logs"
PID_FILE = LOGS_DIR / "server.pid"
LOG_FILE = LOGS_DIR / "server.log"
ENV_FILE = PROJECT_ROOT / ".env"


def _load_dotenv(env_path: Path) -> None:
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def _configure_logger() -> logging.Logger:
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("pineharvest.supervisor")
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        handler = RotatingFileHandler(
            LOG_FILE,
            maxBytes=2 * 1024 * 1024,
            backupCount=3,
            encoding="utf-8",
        )
        handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
        logger.addHandler(handler)
    return logger


def _is_healthy_local(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=2.5) as resp:
            return resp.status == 200
    except Exception:
        return False


def _is_port_in_use(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(1.0)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def run_forever() -> None:
    _load_dotenv(ENV_FILE)
    logger = _configure_logger()
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8000"))

    if _is_healthy_local(port):
        logger.info("PineHarvest server is already healthy on port %d; exiting duplicate launcher.", port)
        return

    if _is_port_in_use(port):
        logger.error("Port %d is already occupied by another process.", port)
        return

    PID_FILE.write_text(str(os.getpid()), encoding="utf-8")
    stopping = False
    child_proc: subprocess.Popen[bytes] | None = None

    def _handle_stop(signum, _frame) -> None:
        nonlocal stopping
        stopping = True
        logger.info("Received signal %s; shutting down PineHarvest server.", signum)
        if child_proc and child_proc.poll() is None:
            child_proc.terminate()

    signal.signal(signal.SIGTERM, _handle_stop)
    signal.signal(signal.SIGINT, _handle_stop)

    # Prefer python.exe inside the same Scripts/bin directory as sys.executable
    py_dir = Path(sys.executable).resolve().parent
    py_console = py_dir / ("python.exe" if os.name == "nt" else "python")
    py_exec = str(py_console if py_console.exists() else Path(sys.executable))

    creation_flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    backoff = 2

    try:
        while not stopping:
            cmd = [
                py_exec,
                "-m",
                "uvicorn",
                "backend.app:app",
                "--host",
                host,
                "--port",
                str(port),
                "--workers",
                "1",
            ]
            logger.info("Starting Uvicorn worker: %s", " ".join(cmd))
            start_ts = time.monotonic()
            with LOG_FILE.open("ab") as log_out:
                child_proc = subprocess.Popen(
                    cmd,
                    cwd=str(PROJECT_ROOT),
                    stdout=log_out,
                    stderr=subprocess.STDOUT,
                    creationflags=creation_flags,
                )
                PID_FILE.write_text(f"{os.getpid()},{child_proc.pid}", encoding="utf-8")
                rc = child_proc.wait()

            if stopping:
                break
            uptime = time.monotonic() - start_ts
            backoff = 2 if uptime > 30 else min(20, backoff * 2)
            logger.warning("Uvicorn exited with code %s after %.1fs; restarting in %ds...", rc, uptime, backoff)
            time.sleep(backoff)
    finally:
        if PID_FILE.exists():
            try:
                PID_FILE.unlink()
            except OSError:
                pass


if __name__ == "__main__":
    run_forever()
