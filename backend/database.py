"""SQLite persistence for farmer accounts, field scans, verification feedback, and analytics."""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from backend.config import DB_PATH


class ScanRepository:
    """Thread-safe SQLite repository for farmer accounts and pineapple harvest logs."""

    def __init__(self, db_path: Path = DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.init_db()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def init_db(self) -> None:
        """Create users & scans tables and migrate legacy schemas safely."""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_uid TEXT UNIQUE NOT NULL,
                    email TEXT NOT NULL DEFAULT '',
                    display_name TEXT NOT NULL,
                    farm_name TEXT NOT NULL DEFAULT 'My Pineapple Farm',
                    avatar_url TEXT NOT NULL DEFAULT '',
                    auth_provider TEXT NOT NULL DEFAULT 'farmer_local',
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS scans (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    user_uid TEXT NOT NULL DEFAULT 'guest',
                    field_block TEXT NOT NULL DEFAULT 'Main Field',
                    source_type TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    pineapple_detected INTEGER NOT NULL,
                    pineapple_count INTEGER NOT NULL,
                    ready_count INTEGER NOT NULL,
                    overall_stage_code TEXT NOT NULL,
                    overall_stage_label TEXT NOT NULL,
                    overall_confidence REAL NOT NULL,
                    inference_ms REAL NOT NULL,
                    summary TEXT NOT NULL,
                    verified_stage TEXT,
                    notes TEXT,
                    payload_json TEXT NOT NULL
                )
                """
            )
            cols = {r["name"] for r in conn.execute("PRAGMA table_info(scans)").fetchall()}
            if "user_uid" not in cols:
                conn.execute("ALTER TABLE scans ADD COLUMN user_uid TEXT NOT NULL DEFAULT 'guest'")
            if "field_block" not in cols:
                conn.execute("ALTER TABLE scans ADD COLUMN field_block TEXT NOT NULL DEFAULT 'Main Field'")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_scans_created_at ON scans(created_at DESC)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_scans_user_uid ON scans(user_uid)")

    def upsert_user(
        self,
        *,
        user_uid: str,
        display_name: str,
        email: str = "",
        farm_name: str = "My Pineapple Farm",
        avatar_url: str = "",
        auth_provider: str = "farmer_local",
    ) -> dict[str, Any]:
        """Create or update a farmer account profile."""
        now_iso = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            existing = conn.execute("SELECT * FROM users WHERE user_uid = ?", (user_uid,)).fetchone()
            if existing:
                conn.execute(
                    """
                    UPDATE users
                    SET email = CASE WHEN ? != '' THEN ? ELSE email END,
                        display_name = CASE WHEN ? != '' THEN ? ELSE display_name END,
                        farm_name = CASE WHEN ? != '' THEN ? ELSE farm_name END,
                        avatar_url = CASE WHEN ? != '' THEN ? ELSE avatar_url END,
                        auth_provider = ?
                    WHERE user_uid = ?
                    """,
                    (
                        email, email,
                        display_name, display_name,
                        farm_name, farm_name,
                        avatar_url, avatar_url,
                        auth_provider,
                        user_uid,
                    ),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO users (user_uid, email, display_name, farm_name, avatar_url, auth_provider, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (user_uid, email, display_name, farm_name, avatar_url, auth_provider, now_iso),
                )
            row = conn.execute("SELECT * FROM users WHERE user_uid = ?", (user_uid,)).fetchone()
        return dict(row)

    def get_user(self, user_uid: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM users WHERE user_uid = ?", (user_uid,)).fetchone()
        return dict(row) if row else None

    def save_scan(
        self,
        *,
        created_at: str,
        source_type: str,
        filename: str,
        payload: dict[str, Any],
        user_uid: str = "guest",
        field_block: str = "Main Field",
    ) -> int:
        """Persist an analysis response scoped to a farmer account and return the scan ID."""
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO scans (
                    created_at, user_uid, field_block, source_type, filename,
                    pineapple_detected, pineapple_count, ready_count,
                    overall_stage_code, overall_stage_label, overall_confidence,
                    inference_ms, summary, payload_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    created_at,
                    user_uid,
                    field_block or "Main Field",
                    source_type,
                    filename,
                    int(bool(payload["pineapple_detected"])),
                    int(payload["pineapple_count"]),
                    int(payload["ready_count"]),
                    str(payload["overall_stage_code"]),
                    str(payload["overall_stage_label"]),
                    float(payload["overall_confidence"]),
                    float(payload["inference_ms"]),
                    str(payload["summary"]),
                    json.dumps(payload),
                ),
            )
            return int(cur.lastrowid)

    @staticmethod
    def _row_to_dict(row: sqlite3.Row, include_payload: bool = False) -> dict[str, Any]:
        return {
            "id": int(row["id"]),
            "created_at": str(row["created_at"]),
            "user_uid": str(row["user_uid"]),
            "field_block": str(row["field_block"]),
            "source_type": str(row["source_type"]),
            "filename": str(row["filename"]),
            "pineapple_detected": bool(row["pineapple_detected"]),
            "pineapple_count": int(row["pineapple_count"]),
            "ready_count": int(row["ready_count"]),
            "overall_stage_code": str(row["overall_stage_code"]),
            "overall_stage_label": str(row["overall_stage_label"]),
            "overall_confidence": float(row["overall_confidence"]),
            "inference_ms": float(row["inference_ms"]),
            "summary": str(row["summary"]),
            "verified_stage": row["verified_stage"],
            "notes": row["notes"],
            "payload_json": json.loads(row["payload_json"]) if include_payload else None,
        }

    def list_scans(self, limit: int = 30, user_uid: str | None = None) -> list[dict[str, Any]]:
        """Return most recent scan summaries, optionally scoped to one farmer."""
        safe_limit = max(1, min(int(limit), 200))
        with self._connect() as conn:
            if user_uid:
                rows = conn.execute(
                    "SELECT * FROM scans WHERE user_uid = ? ORDER BY id DESC LIMIT ?",
                    (user_uid, safe_limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM scans ORDER BY id DESC LIMIT ?",
                    (safe_limit,),
                ).fetchall()
        return [self._row_to_dict(r, include_payload=False) for r in rows]

    def get_scan(self, scan_id: int, user_uid: str | None = None) -> dict[str, Any] | None:
        """Fetch a full scan record including stored detection payload."""
        with self._connect() as conn:
            if user_uid:
                row = conn.execute(
                    "SELECT * FROM scans WHERE id = ? AND user_uid = ?",
                    (scan_id, user_uid),
                ).fetchone()
            else:
                row = conn.execute("SELECT * FROM scans WHERE id = ?", (scan_id,)).fetchone()
        return self._row_to_dict(row, include_payload=True) if row else None

    def update_feedback(
        self,
        scan_id: int,
        verified_stage: str,
        notes: str = "",
        user_uid: str | None = None,
    ) -> bool:
        """Store human ground-truth stage verification on a scan."""
        with self._connect() as conn:
            if user_uid:
                cur = conn.execute(
                    "UPDATE scans SET verified_stage = ?, notes = ? WHERE id = ? AND user_uid = ?",
                    (verified_stage, notes, scan_id, user_uid),
                )
            else:
                cur = conn.execute(
                    "UPDATE scans SET verified_stage = ?, notes = ? WHERE id = ?",
                    (verified_stage, notes, scan_id),
                )
            return cur.rowcount > 0

    def delete_scan(self, scan_id: int, user_uid: str | None = None) -> bool:
        """Remove a scan entry by ID."""
        with self._connect() as conn:
            if user_uid:
                cur = conn.execute(
                    "DELETE FROM scans WHERE id = ? AND user_uid = ?",
                    (scan_id, user_uid),
                )
            else:
                cur = conn.execute("DELETE FROM scans WHERE id = ?", (scan_id,))
            return cur.rowcount > 0

    def get_analytics(self, user_uid: str | None = None) -> dict[str, Any]:
        """Compute aggregate harvest readiness statistics for a farmer or globally."""
        where_clause = "WHERE user_uid = ?" if user_uid else ""
        params = (user_uid,) if user_uid else ()
        with self._connect() as conn:
            summary_row = conn.execute(
                f"""
                SELECT
                    COUNT(*) AS total_scans,
                    COALESCE(SUM(pineapple_count), 0) AS pineapples_detected_total,
                    COALESCE(SUM(ready_count), 0) AS ready_to_harvest_total,
                    COALESCE(SUM(CASE WHEN pineapple_detected = 0 THEN 1 ELSE 0 END), 0) AS non_pineapple_rejections,
                    COALESCE(AVG(inference_ms), 0.0) AS avg_inference_ms
                FROM scans {where_clause}
                """,
                params,
            ).fetchone()
            stage_rows = conn.execute(
                f"SELECT overall_stage_code, COUNT(*) AS cnt FROM scans {where_clause} GROUP BY overall_stage_code",
                params,
            ).fetchall()

        breakdown = {str(r["overall_stage_code"]): int(r["cnt"]) for r in stage_rows}
        return {
            "total_scans": int(summary_row["total_scans"]),
            "pineapples_detected_total": int(summary_row["pineapples_detected_total"]),
            "ready_to_harvest_total": int(summary_row["ready_to_harvest_total"]),
            "non_pineapple_rejections": int(summary_row["non_pineapple_rejections"]),
            "avg_inference_ms": round(float(summary_row["avg_inference_ms"]), 1),
            "stage_breakdown": breakdown,
        }
