"""SQLite persistence for pineapple scan history, user verification feedback, and analytics."""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from backend.config import DB_PATH


class ScanRepository:
    """Thread-safe SQLite repository for pineapple harvest inspection logs."""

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
        """Create scans table and index if absent."""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS scans (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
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
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_scans_created_at ON scans(created_at DESC)"
            )

    def save_scan(
        self,
        *,
        created_at: str,
        source_type: str,
        filename: str,
        payload: dict[str, Any],
    ) -> int:
        """Persist an analysis response and return the new scan ID."""
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO scans (
                    created_at, source_type, filename, pineapple_detected,
                    pineapple_count, ready_count, overall_stage_code,
                    overall_stage_label, overall_confidence, inference_ms,
                    summary, payload_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    created_at,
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
        item = {
            "id": int(row["id"]),
            "created_at": str(row["created_at"]),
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
        return item

    def list_scans(self, limit: int = 30) -> list[dict[str, Any]]:
        """Return most recent scan summaries."""
        safe_limit = max(1, min(int(limit), 200))
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM scans ORDER BY id DESC LIMIT ?",
                (safe_limit,),
            ).fetchall()
        return [self._row_to_dict(r, include_payload=False) for r in rows]

    def get_scan(self, scan_id: int) -> dict[str, Any] | None:
        """Fetch a full scan record including stored detection payload."""
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM scans WHERE id = ?", (scan_id,)).fetchone()
        return self._row_to_dict(row, include_payload=True) if row else None

    def update_feedback(self, scan_id: int, verified_stage: str, notes: str = "") -> bool:
        """Store human ground-truth stage verification on a scan."""
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE scans SET verified_stage = ?, notes = ? WHERE id = ?",
                (verified_stage, notes, scan_id),
            )
            return cur.rowcount > 0

    def delete_scan(self, scan_id: int) -> bool:
        """Remove a scan entry by ID."""
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM scans WHERE id = ?", (scan_id,))
            return cur.rowcount > 0

    def get_analytics(self) -> dict[str, Any]:
        """Compute aggregate harvest readiness and scanner performance statistics."""
        with self._connect() as conn:
            summary_row = conn.execute(
                """
                SELECT
                    COUNT(*) AS total_scans,
                    COALESCE(SUM(pineapple_count), 0) AS pineapples_detected_total,
                    COALESCE(SUM(ready_count), 0) AS ready_to_harvest_total,
                    COALESCE(SUM(CASE WHEN pineapple_detected = 0 THEN 1 ELSE 0 END), 0) AS non_pineapple_rejections,
                    COALESCE(AVG(inference_ms), 0.0) AS avg_inference_ms
                FROM scans
                """
            ).fetchone()
            stage_rows = conn.execute(
                "SELECT overall_stage_code, COUNT(*) AS cnt FROM scans GROUP BY overall_stage_code"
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
