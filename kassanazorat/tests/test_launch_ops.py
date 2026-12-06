import os
import tempfile
import unittest

from fastapi.testclient import TestClient

from backend.database import get_conn, init_db
from backend.main import app
from backend.seed import seed_all


class TestLaunchOperations(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        os.environ["DEMO_SEED_PASSWORD"] = "OwnerPass123!"
        os.environ["KASSANAZORAT_DB_PATH"] = os.path.join(self.tmp_dir.name, "launch.db")
        init_db()
        seed_all(print_credentials=False)
        self.client = TestClient(app)

    def tearDown(self):
        self.tmp_dir.cleanup()

    def _login(self, email: str, password: str) -> str:
        r = self.client.post("/api/v2/auth/login", json={"email": email, "password": password})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["access_token"]

    def test_public_status_page_and_api(self):
        r_api = self.client.get("/api/v2/status")
        self.assertEqual(r_api.status_code, 200)
        data = r_api.json()
        self.assertEqual(data["api"], "ok")
        self.assertIn("edge_devices", data)
        self.assertIn("telegram", data)

        r_html = self.client.get("/status")
        self.assertEqual(r_html.status_code, 200)
        self.assertIn("KassaNazorat", r_html.text)

    def test_pilot_ops_board_consent_export_decision_and_churn(self):
        token = self._login("owner@kassanazorat.uz", "OwnerPass123!")
        headers = {"Authorization": f"Bearer {token}"}

        r_board = self.client.get("/api/v2/superadmin/pilots-board", headers=headers)
        self.assertEqual(r_board.status_code, 200)
        self.assertIn("items", r_board.json())

        with get_conn() as conn:
            conn.execute("DELETE FROM consent_records")

        r_exp_fail = self.client.post("/api/v2/pilot/dataset/export", headers=headers)
        self.assertEqual(r_exp_fail.status_code, 403)

        r_consent = self.client.post(
            "/api/v2/legal/consents",
            headers=headers,
            json={"cashier_id": "Kassir Ali", "document_version": "v1.0-uz", "signed_name": "Ali Valiyev"},
        )
        self.assertEqual(r_consent.status_code, 200, r_consent.text)

        r_exp_ok = self.client.post("/api/v2/pilot/dataset/export", headers=headers)
        self.assertEqual(r_exp_ok.status_code, 200, r_exp_ok.text)
        self.assertTrue(r_exp_ok.json()["consent_verified"])

        r_dec = self.client.get("/api/v2/pilot/decision", headers=headers)
        self.assertEqual(r_dec.status_code, 200)
        self.assertIn("pilot_criteria", r_dec.json())

        r_conv = self.client.post("/api/v2/pilot/convert-to-paid?plan_code=pro&registers_count=2", headers=headers)
        self.assertEqual(r_conv.status_code, 200, r_conv.text)
        self.assertEqual(r_conv.json()["plan_code"], "pro")

        r_churn = self.client.get("/api/v2/superadmin/churn-risks", headers=headers)
        self.assertEqual(r_churn.status_code, 200)
        self.assertIn("items", r_churn.json())
