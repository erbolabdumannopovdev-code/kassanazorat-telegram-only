"""Locust load test script targeting 1,000 registers / 100 events/s (results: o'lchanmagan until run)."""

import hashlib
import hmac
import json
import time
import uuid
from datetime import datetime, timezone

try:
    from locust import HttpUser, between, task  # type: ignore
except ImportError:
    HttpUser = object  # type: ignore
    def between(a, b): return None  # type: ignore
    def task(fn): return fn  # type: ignore


class EdgeLoadUser(HttpUser):
    wait_time = between(0.05, 0.2)

    @task
    def send_event(self):
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        ev = {
            "event_id": str(uuid.uuid4()),
            "device_id": "edge-tashkent-01",
            "store_id": "store-chilonzor-01",
            "register_id": "kassa-1",
            "type": "queue_long",
            "ts_start": now,
            "ts_end": now,
            "confidence": 0.9,
            "zone_path": [],
            "queue_count": 5,
            "meta": {"fps": 15.0, "model_version": "v2", "config_hash": "load"},
        }
        raw = json.dumps(ev).encode("utf-8")
        sig = hmac.new(b"dev-secret-kassa-1", raw, hashlib.sha256).hexdigest()
        self.client.post(
            "/ingest/events",
            data=raw,
            headers={"X-Device-Id": "edge-tashkent-01", "X-Signature": sig, "X-Timestamp": str(int(time.time()))},
        )
