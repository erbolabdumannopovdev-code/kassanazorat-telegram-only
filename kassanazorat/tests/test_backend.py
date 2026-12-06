import json
import os
import tempfile
import unittest
import uuid
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from backend.database import init_db
from backend.main import app
from backend.security import compute_hmac_signature


class TestBackendAPI(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp_dir.name, "test_kassanazorat.db")
        os.environ["KASSANAZORAT_DB_PATH"] = self.db_path
        init_db()
        self.client = TestClient(app)
        self.device_id = "edge-tashkent-01"
        self.device_secret = "dev-secret-kassa-1"

    def tearDown(self):
        self.tmp_dir.cleanup()

    def _signed_post_event(self, payload: dict, secret: str = None, device_id: str = None):
        raw = json.dumps(payload).encode("utf-8")
        sig = compute_hmac_signature(raw, secret or self.device_secret)
        headers = {
            "Content-Type": "application/json",
            "X-Device-Id": device_id or self.device_id,
            "X-Signature": sig,
        }
        return self.client.post("/api/v1/events", data=raw, headers=headers)

    def _make_event(self, event_type="bypass_scan", queue_count=None, zone_path=None):
        now = datetime.now(timezone.utc)
        return {
            "event_id": str(uuid.uuid4()),
            "device_id": self.device_id,
            "store_id": "store-chilonzor-01",
            "register_id": "kassa-1",
            "type": event_type,
            "ts_start": (now - timedelta(seconds=2)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "ts_end": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "confidence": 0.88,
            "zone_path": zone_path if zone_path is not None else ["green", "red"],
            "queue_count": queue_count,
            "evidence": {"thumbnail_b64": None, "blurred": True},
            "meta": {
                "fps": 15.0,
                "model_version": "yolo11n+mog2-v1",
                "config_hash": "cfg-01",
            },
        }

    def test_health_reports_unmeasured_accuracy(self):
        resp = self.client.get("/health")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["status"], "ok")
        self.assertEqual(data["accuracy_status"], "o'lchanmagan")

    def test_hmac_rejected_without_headers_or_bad_signature(self):
        ev = self._make_event()
        resp_missing = self.client.post("/api/v1/events", json=ev)
        self.assertEqual(resp_missing.status_code, 401)

        resp_bad = self._signed_post_event(ev, secret="wrong-secret")
        self.assertEqual(resp_bad.status_code, 401)

    def test_event_ingestion_idempotency_and_pos_mismatch(self):
        ev = self._make_event(event_type="bypass_scan")
        r1 = self._signed_post_event(ev)
        self.assertEqual(r1.status_code, 200)
        d1 = r1.json()
        self.assertFalse(d1["duplicate"])
        # Because no POS receipt was ingested within +-15s, pos_mismatch should be auto-created
        self.assertTrue(d1["pos_mismatch_created"])

        # Re-send same event_id -> idempotent duplicate=True
        r2 = self._signed_post_event(ev)
        self.assertEqual(r2.status_code, 200)
        self.assertTrue(r2.json()["duplicate"])

        # Verify events list has bypass_scan + pos_mismatch = 2 items
        ev_list = self.client.get("/api/v1/events").json()
        self.assertEqual(ev_list["count"], 2)

    def test_queue_long_validation_and_ingestion(self):
        bad_q = self._make_event(event_type="queue_long", queue_count=3)
        r_bad = self._signed_post_event(bad_q)
        self.assertEqual(r_bad.status_code, 422)

        good_q = self._make_event(event_type="queue_long", queue_count=6, zone_path=[])
        r_good = self._signed_post_event(good_q)
        self.assertEqual(r_good.status_code, 200)
        self.assertFalse(r_good.json()["duplicate"])

    def test_pilot_application_persisted_to_db(self):
        payload = {
            "store_name": "Baraka Minimarket",
            "business_type": "minimarket",
            "city": "Toshkent",
            "registers_count": 3,
            "contact_name": "Azizbek",
            "phone": "+998901234567",
            "telegram_handle": "@azizbek_demo",
            "notes": "3 ta kassa uchun pilot",
        }
        r_post = self.client.post("/api/v1/pilots", json=payload)
        self.assertEqual(r_post.status_code, 200)
        self.assertEqual(r_post.json()["status"], "saqlandi")

        r_get = self.client.get("/api/v1/pilots")
        self.assertEqual(r_get.status_code, 200)
        items = r_get.json()["items"]
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["store_name"], "Baraka Minimarket")

    def test_pos_receipt_and_export_and_roi(self):
        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        r_pos = self.client.post(
            "/api/v1/pos/receipts",
            json={
                "receipt_id": "chk-001",
                "store_id": "store-chilonzor-01",
                "register_id": "kassa-1",
                "ts": now_iso,
                "items_count": 4,
                "total_uzs": 72000,
            },
        )
        self.assertEqual(r_pos.status_code, 200)

        # Trigger simulator
        r_sim = self.client.post(
            "/api/v1/simulator/trigger",
            json={"scenario": "queue_long", "register_id": "kassa-2"},
        )
        self.assertEqual(r_sim.status_code, 200)
        self.assertTrue(r_sim.json()["hmac_verified"])

        # CSV & JSON export
        r_csv = self.client.get("/api/v1/events/export?format=csv")
        self.assertEqual(r_csv.status_code, 200)
        self.assertIn("event_id,device_id", r_csv.text)

        r_json = self.client.get("/api/v1/events/export?format=json")
        self.assertEqual(r_json.status_code, 200)
        self.assertGreaterEqual(r_json.json()["count"], 1)

        # ROI
        r_roi = self.client.post("/api/v1/roi", json={"registers_count": 3})
        self.assertEqual(r_roi.status_code, 200)
        self.assertIn("o'lchanmagan", r_roi.json()["disclaimer"])

        # Shift rating
        r_shift = self.client.get("/api/v1/shifts/rating")
        self.assertEqual(r_shift.status_code, 200)
        self.assertEqual(len(r_shift.json()["ratings"]), 3)


if __name__ == "__main__":
    unittest.main()
