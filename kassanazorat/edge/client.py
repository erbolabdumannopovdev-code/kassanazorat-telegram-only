import hashlib
import hmac
import json
import sqlite3
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

from edge.config import EdgeConfig


class EdgeEventClient:
    """Contract-compliant event builder with HMAC-SHA256, X-Timestamp, SQLite offline queue & exponential backoff."""

    def __init__(self, config: EdgeConfig, offline_db_path: Optional[Path] = None):
        self.config = config
        self.offline_db_path = Path(offline_db_path or config.backend.offline_db_path)
        self._init_queue_db()

    def _init_queue_db(self) -> None:
        self.offline_db_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(str(self.offline_db_path)) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS offline_queue (
                    event_id TEXT PRIMARY KEY,
                    payload_json TEXT NOT NULL,
                    attempts INTEGER NOT NULL DEFAULT 0,
                    next_retry_ts REAL NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def build_event(
        self,
        event_type: str,
        confidence: float,
        zone_path: List[str],
        queue_count: Optional[int] = None,
        duration_sec: float = 2.0,
        evidence: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        now = datetime.now(timezone.utc)
        start = now - timedelta(seconds=duration_sec)
        return {
            "event_id": str(uuid.uuid4()),
            "device_id": self.config.device_id,
            "store_id": self.config.store_id,
            "register_id": self.config.register_id,
            "type": event_type,
            "ts_start": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "ts_end": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "confidence": confidence,
            "zone_path": zone_path,
            "queue_count": queue_count,
            "evidence": evidence if evidence is not None else {"thumbnail_b64": None, "blurred": True},
            "meta": {
                "fps": self.config.fps,
                "model_version": self.config.model_version,
                "config_hash": self.config.config_hash,
            },
        }

    def sign_payload(self, raw_body: bytes) -> str:
        return hmac.new(
            key=self.config.device_secret.encode("utf-8"),
            msg=raw_body,
            digestmod=hashlib.sha256,
        ).hexdigest()

    def _headers(self, raw_body: bytes) -> Dict[str, str]:
        return {
            "Content-Type": "application/json",
            "X-Device-Id": self.config.device_id,
            "X-Signature": self.sign_payload(raw_body),
            "X-Timestamp": str(int(time.time())),
        }

    def enqueue_offline(self, event: Dict[str, Any], attempts: int = 0) -> None:
        backoff = min(300.0, float(2**attempts)) if attempts > 0 else 0.0
        next_ts = time.time() + backoff
        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with sqlite3.connect(str(self.offline_db_path)) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO offline_queue (event_id, payload_json, attempts, next_retry_ts, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (event["event_id"], json.dumps(event), attempts, next_ts, now_iso),
            )
            conn.commit()

    def queue_size(self) -> int:
        with sqlite3.connect(str(self.offline_db_path)) as conn:
            return int(conn.execute("SELECT COUNT(*) FROM offline_queue").fetchone()[0])

    def send_event(self, event: Dict[str, Any], client: Optional[httpx.Client] = None) -> bool:
        raw_body = json.dumps(event).encode("utf-8")
        url = f"{self.config.backend.url.rstrip('/')}{self.config.backend.ingest_path}"
        headers = self._headers(raw_body)
        try:
            if client is not None:
                resp = client.post(url, data=raw_body, headers=headers, timeout=self.config.backend.timeout_seconds)
            else:
                with httpx.Client() as c:
                    resp = c.post(url, data=raw_body, headers=headers, timeout=self.config.backend.timeout_seconds)
            if resp.status_code == 200:
                return True
            self.enqueue_offline(event, attempts=1)
            return False
        except Exception:
            self.enqueue_offline(event, attempts=1)
            return False

    def flush_offline_queue(self, client: Optional[httpx.Client] = None, force: bool = False) -> int:
        now = time.time()
        with sqlite3.connect(str(self.offline_db_path)) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT * FROM offline_queue WHERE ? OR next_retry_ts <= ? ORDER BY created_at ASC",
                (1 if force else 0, now),
            ).fetchall()

        if not rows:
            return 0

        url = f"{self.config.backend.url.rstrip('/')}{self.config.backend.ingest_path}"
        sent_count = 0
        for row in rows:
            event = json.loads(row["payload_json"])
            raw_body = json.dumps(event).encode("utf-8")
            headers = self._headers(raw_body)
            try:
                if client is not None:
                    resp = client.post(url, data=raw_body, headers=headers, timeout=self.config.backend.timeout_seconds)
                else:
                    with httpx.Client() as c:
                        resp = c.post(url, data=raw_body, headers=headers, timeout=self.config.backend.timeout_seconds)
                if resp.status_code == 200:
                    with sqlite3.connect(str(self.offline_db_path)) as conn:
                        conn.execute("DELETE FROM offline_queue WHERE event_id = ?", (row["event_id"],))
                        conn.commit()
                    sent_count += 1
                else:
                    self.enqueue_offline(event, attempts=int(row["attempts"]) + 1)
            except Exception:
                self.enqueue_offline(event, attempts=int(row["attempts"]) + 1)
        return sent_count
