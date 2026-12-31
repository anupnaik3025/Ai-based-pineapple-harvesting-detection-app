"""Security controls: rate limiting, magic-byte image validation, input sanitization, and HTTP headers."""
from __future__ import annotations

import io
import os
import re
import threading
import time
from collections import defaultdict, deque
from typing import Callable

from fastapi import HTTPException, Request, Response
from PIL import Image, ImageOps
from starlette.middleware.base import BaseHTTPMiddleware

# Guard against decompression-bomb attacks (limit ~25 MP)
Image.MAX_IMAGE_PIXELS = 25_000_000

CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")
HTML_TAG_RE = re.compile(r"<[^>]+>")


def sanitize_text(value: str, *, max_len: int = 100, default: str = "") -> str:
    """Strip HTML tags and control characters from user-supplied text."""
    cleaned = HTML_TAG_RE.sub("", value or "")
    cleaned = CONTROL_CHARS_RE.sub("", cleaned).strip()
    if not cleaned:
        return default
    return cleaned[:max_len]


def validate_safe_image_bytes(raw_bytes: bytes, *, max_bytes: int) -> bytes:
    """Verify image size, magic signature, and structural integrity before AI inference."""
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Image payload is empty.")
    if len(raw_bytes) > max_bytes:
        raise HTTPException(status_code=413, detail="Image exceeds maximum allowed size.")

    # Quick magic-byte check before invoking image decoder
    is_jpeg = raw_bytes.startswith(b"\xff\xd8\xff")
    is_png = raw_bytes.startswith(b"\x89PNG\r\n\x1a\n")
    is_webp = len(raw_bytes) >= 12 and raw_bytes[:4] == b"RIFF" and raw_bytes[8:12] == b"WEBP"
    is_bmp = raw_bytes.startswith(b"BM")
    if not (is_jpeg or is_png or is_webp or is_bmp):
        raise HTTPException(status_code=415, detail="Unsupported or malformed image header.")

    try:
        with Image.open(io.BytesIO(raw_bytes)) as probe:
            probe.verify()
        # Re-open and strip EXIF GPS/device metadata while preserving pixel orientation
        with Image.open(io.BytesIO(raw_bytes)) as img:
            clean = ImageOps.exif_transpose(img).convert("RGB")
            out = io.BytesIO()
            clean.save(out, format="JPEG", quality=92)
            return out.getvalue()
    except Image.DecompressionBombError as exc:
        raise HTTPException(status_code=413, detail="Image dimensions exceed safety limits.") from exc
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Corrupted or unreadable image file.") from exc


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter per client IP and bucket."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str, *, limit: int, window_seconds: int = 60) -> int | None:
        """Return None if allowed, or retry_after_seconds if rate-limited."""
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            dq = self._hits[key]
            while dq and dq[0] <= cutoff:
                dq.popleft()
            if len(dq) >= limit:
                retry_after = max(1, int(window_seconds - (now - dq[0])) + 1)
                return retry_after
            dq.append(now)
            return None


class SecurityMiddleware(BaseHTTPMiddleware):
    """Apply strict security headers, no-store on auth routes, and request rate limiting."""

    def __init__(self, app, rate_limiter: SlidingWindowRateLimiter | None = None) -> None:
        super().__init__(app)
        self.limiter = rate_limiter or SlidingWindowRateLimiter()

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        path = request.url.path
        client_ip = request.client.host if request.client else "unknown"

        if path.startswith("/api/auth/"):
            retry = self.limiter.check(f"auth:{client_ip}", limit=20, window_seconds=60)
            if retry is not None:
                return Response(
                    content='{"detail":"Too many authentication attempts. Please wait a minute."}',
                    status_code=429,
                    media_type="application/json",
                    headers={"Retry-After": str(retry)},
                )
        elif path.startswith("/api/analyze/"):
            retry = self.limiter.check(f"analyze:{client_ip}", limit=60, window_seconds=60)
            if retry is not None:
                return Response(
                    content='{"detail":"Rate limit exceeded. Slow down image scanning."}',
                    status_code=429,
                    media_type="application/json",
                    headers={"Retry-After": str(retry)},
                )

        response: Response = await call_next(request)
        in_hf_space = bool(os.environ.get("SPACE_ID") or os.environ.get("SPACE_HOST"))
        response.headers["X-Content-Type-Options"] = "nosniff"
        if not in_hf_space:
            response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(self), microphone=(), geolocation=()"
        frame_ancestors = (
            "frame-ancestors https://huggingface.co https://*.hf.space 'self'"
            if in_hf_space
            else "frame-ancestors 'none'"
        )
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self' https://accounts.google.com/gsi/client; "
            "style-src 'self' 'unsafe-inline' https://accounts.google.com/gsi/style; "
            "img-src 'self' data: blob: https://*.googleusercontent.com; "
            "connect-src 'self' https://accounts.google.com/gsi/; "
            "frame-src https://accounts.google.com/gsi/; "
            f"{frame_ancestors}; "
            "object-src 'none'; base-uri 'self'"
        )
        if path.startswith("/api/auth/") or path.startswith("/api/history"):
            response.headers["Cache-Control"] = "no-store, max-age=0"
        return response
