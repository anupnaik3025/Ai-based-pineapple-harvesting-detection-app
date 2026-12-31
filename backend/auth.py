"""Farmer user authentication, HMAC session tokens, and Google ID token verification."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from backend.config import DATA_STORAGE_DIR

SECRET_FILE = DATA_STORAGE_DIR / ".auth_secret"
GOOGLE_TOKENINFO_URL = "https://oauth2.googleapis.com/tokeninfo"


def get_google_client_id() -> str:
    """Return configured Google OAuth Web/Android Client ID if set."""
    return os.environ.get("GOOGLE_CLIENT_ID", "").strip()


def _get_signing_secret() -> bytes:
    env_secret = os.environ.get("APP_AUTH_SECRET", "").strip()
    if env_secret:
        return env_secret.encode("utf-8")
    if SECRET_FILE.exists():
        return SECRET_FILE.read_bytes().strip()
    token = secrets.token_hex(32)
    SECRET_FILE.parent.mkdir(parents=True, exist_ok=True)
    SECRET_FILE.write_text(token, encoding="utf-8")
    return token.encode("utf-8")


def issue_session_token(user_uid: str, ttl_seconds: int = 30 * 86400) -> str:
    """Create a signed HMAC-SHA256 bearer token for a farmer account."""
    payload = json.dumps({"uid": user_uid, "exp": int(time.time()) + ttl_seconds}, separators=(",", ":")).encode("utf-8")
    b64 = base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")
    sig = hmac.new(_get_signing_secret(), b64.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{b64}.{sig}"


def verify_session_token(token: str) -> str | None:
    """Validate bearer token and return user_uid if authentic and unexpired."""
    if not token or "." not in token:
        return None
    try:
        b64, sig = token.split(".", 1)
        expected = hmac.new(_get_signing_secret(), b64.encode("ascii"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return None
        padded = b64 + "=" * (-len(b64) % 4)
        data = json.loads(base64.urlsafe_b64decode(padded).decode("utf-8"))
        if int(data.get("exp", 0)) < int(time.time()):
            return None
        return str(data.get("uid", "")) or None
    except Exception:
        return None


def verify_google_id_token(id_token: str) -> dict[str, Any]:
    """Verify a Google ID token against Google tokeninfo and check aud & verification."""
    client_id = get_google_client_id()
    if not client_id:
        raise ValueError("GOOGLE_CLIENT_ID is not configured on the server.")
    query = urllib.parse.urlencode({"id_token": id_token})
    req = urllib.request.Request(f"{GOOGLE_TOKENINFO_URL}?{query}", headers={"User-Agent": "PineHarvest/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            info = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise ValueError("Google rejected the provided ID token.") from exc
    except Exception as exc:
        raise ValueError(f"Could not reach Google token verification service: {exc}") from exc

    if info.get("aud") != client_id:
        raise ValueError("Google token audience mismatch.")
    if str(info.get("email_verified", "")).lower() != "true":
        raise ValueError("Google account email is not verified.")

    return {
        "user_uid": f"google_{info['sub']}",
        "email": info.get("email", ""),
        "display_name": info.get("name") or info.get("email", "Farmer").split("@")[0],
        "avatar_url": info.get("picture", ""),
    }
