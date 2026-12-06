import json
import os
import tempfile
import time
import unittest
import uuid
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from backend.database import init_db
from backend.main import app
from backend.pos.matcher import EventForMatch, MatchStatus, ReceiptForMatch, match_events_with_receipts
from backend.security import compute_hmac_signature, sanitize_csv_cell
from backend.seed import seed_all


class TestPurePOSMatcher(unittest.TestCase):
    def test_all_four_match_outcomes(self):
        events = [
            EventForMatch("ev-1", "s1", "kassa-1", "bypass_scan", "2026-12-04T10:00:00Z", expected_amount_uzs=50000.0),
            EventForMatch("ev-2", "s1", "kassa-1", "bypass_scan", "2026-12-04T10:05:00Z", expected_amount_uzs=50000.0),
            EventForMatch("ev-3", "s1", "kassa-2", "bypass_scan", "2026-12-04T10:10:00Z"),
        ]
        receipts = [
            ReceiptForMatch("rec-1", "s1", "kassa-1", "2026-12-04T10:00:10Z", 50500.0),  # diff 500 <= 1000 -> Mos
            ReceiptForMatch("rec-2", "s1", "kassa-1", "2026-12-04T10:05:05Z", 40000.0),  # diff 10000 > 1000 -> Summa farqi
            ReceiptForMatch("rec-orphan", "s1", "kassa-3", "2026-12-04T10:20:00Z", 15000.0),  # Chek bor, video yo'q
        ]
        res = match_events_with_receipts(events, receipts, time_window_sec=15, amount_tolerance_uzs=1000.0)
        by_key = {(r.event_id, r.receipt_id): r.match_status for r in res}
        self.assertEqual(by_key[("ev-1", "rec-1")], MatchStatus.MATCHED)
        self.assertEqual(by_key[("ev-2", "rec-2")], MatchStatus.AMOUNT_MISMATCH)
        self.assertEqual(by_key[("ev-3", None)], MatchStatus.MISSING_RECEIPT)
        self.assertEqual(by_key[(None, "rec-orphan")], MatchStatus.RECEIPT_WITHOUT_VIDEO)


class TestProductionBackend(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        os.environ["DEMO_SEED_PASSWORD"] = "OwnerPass123!"
        os.environ["KASSANAZORAT_DB_PATH"] = os.path.join(self.tmp_dir.name, "prod_test.db")
        init_db()
        seed_all(print_credentials=False)
        self.client = TestClient(app)

    def tearDown(self):
        self.tmp_dir.cleanup()

    def _login(self, email: str, password: str) -> dict:
        r = self.client.post("/api/v2/auth/login", json={"email": email, "password": password})
        self.assertEqual(r.status_code, 200)
        return r.json()

    def test_rbac_roles_and_jwt_refresh(self):
        owner_auth = self._login("owner@kassanazorat.uz", "OwnerPass123!")
        viewer_auth = self._login("viewer@kassanazorat.uz", "OwnerPass123!")
        manager_auth = self._login("manager@kassanazorat.uz", "OwnerPass123!")

        # Refresh token works
        r_ref = self.client.post("/api/v2/auth/refresh", json={"refresh_token": owner_auth["refresh_token"]})
        self.assertEqual(r_ref.status_code, 200)
        self.assertIn("access_token", r_ref.json())

        # Viewer cannot review events or update settings
        ev_id = self.client.get("/api/v2/events").json()["items"][0]["event_id"]
        r_v_rev = self.client.post(
            f"/api/v2/events/{ev_id}/review",
            json={"verdict": "tasdiqlandi"},
            headers={"Authorization": f"Bearer {viewer_auth['access_token']}"},
        )
        self.assertEqual(r_v_rev.status_code, 403)

        # Manager cannot update owner-only settings or billing checkout
        r_m_set = self.client.put(
            "/api/v2/settings",
            json={"min_eval_samples": 5},
            headers={"Authorization": f"Bearer {manager_auth['access_token']}"},
        )
        self.assertEqual(r_m_set.status_code, 403)

        # Owner can update settings
        r_o_set = self.client.put(
            "/api/v2/settings",
            json={"min_eval_samples": 5},
            headers={"Authorization": f"Bearer {owner_auth['access_token']}"},
        )
        self.assertEqual(r_o_set.status_code, 200)

    def test_batch_ingest_replay_protection_and_idempotency(self):
        now = datetime.now(timezone.utc)
        ev = {
            "event_id": str(uuid.uuid4()),
            "device_id": "edge-tashkent-01",
            "store_id": "store-chilonzor-01",
            "register_id": "kassa-1",
            "type": "queue_long",
            "ts_start": (now - timedelta(seconds=2)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "ts_end": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "confidence": 0.91,
            "zone_path": [],
            "queue_count": 5,
            "evidence": {"thumbnail_b64": None, "blurred": True},
            "meta": {"fps": 15.0, "model_version": "yolo11n+mog2-v1", "config_hash": "c1"},
        }
        body = json.dumps({"events": [ev]}).encode("utf-8")
        sig = compute_hmac_signature(body, "dev-secret-kassa-1")

        # Stale timestamp rejected
        stale_ts = str(int(time.time()) - 900)
        r_stale = self.client.post(
            "/ingest/events",
            data=body,
            headers={"X-Device-Id": "edge-tashkent-01", "X-Signature": sig, "X-Timestamp": stale_ts},
        )
        self.assertEqual(r_stale.status_code, 401)

        # Fresh timestamp accepted & idempotent on retry
        fresh_ts = str(int(time.time()))
        r_ok = self.client.post(
            "/ingest/events",
            data=body,
            headers={"X-Device-Id": "edge-tashkent-01", "X-Signature": sig, "X-Timestamp": fresh_ts},
        )
        self.assertEqual(r_ok.status_code, 200)
        self.assertFalse(r_ok.json()["results"][0]["duplicate"])

        r_dup = self.client.post(
            "/ingest/events",
            data=body,
            headers={"X-Device-Id": "edge-tashkent-01", "X-Signature": sig, "X-Timestamp": fresh_ts},
        )
        self.assertEqual(r_dup.status_code, 200)
        self.assertTrue(r_dup.json()["results"][0]["duplicate"])

    def test_csv_injection_and_xlsx_export(self):
        self.assertEqual(sanitize_csv_cell("=CMD()"), "'=CMD()")
        self.assertEqual(sanitize_csv_cell("+1+1"), "'+1+1")
        self.assertEqual(sanitize_csv_cell("-2+3"), "'-2+3")
        self.assertEqual(sanitize_csv_cell("@SUM(A1)"), "'@SUM(A1)")

        owner_auth = self._login("owner@kassanazorat.uz", "OwnerPass123!")
        ev_id = self.client.get("/api/v2/events").json()["items"][0]["event_id"]
        self.client.post(
            f"/api/v2/events/{ev_id}/review",
            json={"verdict": "tasdiqlandi", "comment": "=HYPERLINK(\"http://evil\")"},
            headers={"Authorization": f"Bearer {owner_auth['access_token']}"},
        )
        csv_resp = self.client.get("/api/v2/events/export?format=csv")
        self.assertEqual(csv_resp.status_code, 200)
        self.assertIn("'=HYPERLINK", csv_resp.text)

        xlsx_resp = self.client.get("/api/v2/events/export?format=xlsx")
        self.assertEqual(xlsx_resp.status_code, 200)
        self.assertTrue(xlsx_resp.content.startswith(b"PK"))

    def test_evaluation_pilot_criteria_cashier_warning_pdf_telegram_billing(self):
        owner_auth = self._login("owner@kassanazorat.uz", "OwnerPass123!")
        hdrs = {"Authorization": f"Bearer {owner_auth['access_token']}"}

        # Initially < 20 samples -> o'lchanmagan
        acc1 = self.client.get("/api/v2/evaluation/accuracy", headers=hdrs).json()
        self.assertEqual(acc1["status"], "o'lchanmagan")

        # Lower min_eval_samples to 4 and review 4 events (3 confirmed, 1 false)
        self.client.put("/api/v2/settings", json={"min_eval_samples": 4}, headers=hdrs)
        for idx in range(4):
            ev_id = str(uuid.uuid4())
            now = datetime.now(timezone.utc)
            ev = {
                "event_id": ev_id, "device_id": "edge-tashkent-01", "store_id": "store-chilonzor-01",
                "register_id": "kassa-1", "type": "queue_long",
                "ts_start": (now - timedelta(seconds=2)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "ts_end": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "confidence": 0.9, "zone_path": [], "queue_count": 5,
                "evidence": {"thumbnail_b64": None, "blurred": True},
                "meta": {"fps": 15.0, "model_version": "v1", "config_hash": "h1"},
            }
            raw = json.dumps(ev).encode("utf-8")
            sig = compute_hmac_signature(raw, "dev-secret-kassa-1")
            self.client.post("/ingest/events", data=raw, headers={"X-Device-Id": "edge-tashkent-01", "X-Signature": sig, "X-Timestamp": str(int(time.time()))})
            verdict = "tasdiqlandi" if idx < 3 else "notogri_signal"
            self.client.post(f"/api/v2/events/{ev_id}/review", json={"verdict": verdict}, headers=hdrs)

        #Wait: 3/4 = 75% confirmed, 1/4 = 25% false (>20%) -> pilot_passed=False; add 2 more confirmed -> 5/6 = 83.33% >=70%, 1/6 = 16.67% <20% -> True!
        for _ in range(2):
            ev_id = str(uuid.uuid4())
            now = datetime.now(timezone.utc)
            ev = {
                "event_id": ev_id, "device_id": "edge-tashkent-01", "store_id": "store-chilonzor-01",
                "register_id": "kassa-1", "type": "queue_long",
                "ts_start": (now - timedelta(seconds=2)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "ts_end": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "confidence": 0.9, "zone_path": [], "queue_count": 5,
                "evidence": {"thumbnail_b64": None, "blurred": True},
                "meta": {"fps": 15.0, "model_version": "v1", "config_hash": "h1"},
            }
            raw = json.dumps(ev).encode("utf-8")
            sig = compute_hmac_signature(raw, "dev-secret-kassa-1")
            self.client.post("/ingest/events", data=raw, headers={"X-Device-Id": "edge-tashkent-01", "X-Signature": sig, "X-Timestamp": str(int(time.time()))})
            self.client.post(f"/api/v2/events/{ev_id}/review", json={"verdict": "tasdiqlandi"}, headers=hdrs)

        crit = self.client.get("/api/v2/evaluation/pilot-criteria", headers=hdrs).json()
        self.assertTrue(crit["pilot_passed"])

        # Cashier warning
        cashiers = self.client.get("/api/v2/cashiers/stats", headers=hdrs).json()
        self.assertEqual(cashiers["warning"], "signal isbot emas")

        # PDF reports
        self.assertTrue(self.client.get("/api/v2/reports/summary.pdf?period=weekly", headers=hdrs).content.startswith(b"%PDF"))
        self.assertTrue(self.client.get("/api/v2/reports/shift.pdf", headers=hdrs).content.startswith(b"%PDF"))
        self.assertTrue(self.client.get("/api/v2/reports/invoice.pdf?plan_code=chain&billing_cycle=annual&registers_count=4", headers=hdrs).content.startswith(b"%PDF"))

        # Telegram commands
        self.assertEqual(self.client.post("/api/v2/telegram/webhook", json={"text": "/today"}).status_code, 200)
        self.assertEqual(self.client.post("/api/v2/telegram/webhook", json={"text": "/top"}).status_code, 200)
        self.assertEqual(self.client.post("/api/v2/telegram/webhook", json={"text": "/last"}).status_code, 200)

        # Billing sandbox checkout (annual = 10 months)
        bill = self.client.post(
            "/api/v2/billing/checkout",
            json={"plan_code": "starter", "billing_cycle": "annual", "registers_count": 3, "provider": "payme"},
            headers=hdrs,
        ).json()
        self.assertEqual(bill["mode"], "sandbox")
        self.assertEqual(bill["amount_uzs"], 3_900_000.0)

        # Prometheus /metrics
        m_resp = self.client.get("/metrics")
        self.assertEqual(m_resp.status_code, 200)
        self.assertIn("http_requests_total", m_resp.text)


if __name__ == "__main__":
    unittest.main()
