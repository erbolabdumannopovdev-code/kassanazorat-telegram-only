"""Minimal Python SDK for KassaNazorat Open API."""

import hashlib
import hmac
import json
import time
from typing import Any, Dict

import httpx


class KassaNazoratSDK:
    def __init__(self, base_url: str, access_token: str = ""):
        self.base_url = base_url.rstrip("/")
        self.access_token = access_token

    def _headers(self) -> Dict[str, str]:
        h = {"Content-Type": "application/json"}
        if self.access_token:
            h["Authorization"] = f"Bearer {self.access_token}"
        return h

    def list_events(self, limit: int = 50) -> Dict[str, Any]:
        return httpx.get(f"{self.base_url}/api/v2/events?limit={limit}", headers=self._headers(), timeout=10.0).json()

    def send_edge_event(self, device_id: str, device_secret: str, event: Dict[str, Any]) -> Dict[str, Any]:
        raw = json.dumps(event).encode("utf-8")
        sig = hmac.new(device_secret.encode("utf-8"), raw, hashlib.sha256).hexdigest()
        headers = {
            "Content-Type": "application/json",
            "X-Device-Id": device_id,
            "X-Signature": sig,
            "X-Timestamp": str(int(time.time())),
        }
        return httpx.post(f"{self.base_url}/ingest/events", data=raw, headers=headers, timeout=10.0).json()
