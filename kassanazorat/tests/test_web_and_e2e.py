import os
import tempfile
import unittest

from fastapi.testclient import TestClient

from backend.database import init_db
from backend.main import app


class TestWebAndSimulatorE2E(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        os.environ["KASSANAZORAT_DB_PATH"] = os.path.join(self.tmp_dir.name, "web_e2e.db")
        init_db()
        self.client = TestClient(app)

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_web_routes_served(self):
        r_idx = self.client.get("/")
        self.assertEqual(r_idx.status_code, 200)
        self.assertIn("KassaNazorat", r_idx.text)
        self.assertIn("o'lchanmagan", r_idx.text)

        for path in (
            "/static/tokens.css",
            "/static/styles.css",
            "/static/i18n.js",
            "/static/api.js",
            "/static/app.js",
            "/static/manifest.json",
            "/static/sw.js",
        ):
            self.assertEqual(self.client.get(path).status_code, 200, f"Failed static: {path}")

    def test_all_four_simulator_scenarios_and_telegram(self):
        for sc in ("normal_scan", "bypass_scan", "queue_long", "pos_mismatch"):
            resp = self.client.post(
                "/api/v1/simulator/trigger",
                json={"scenario": sc, "register_id": "kassa-1"},
            )
            self.assertEqual(resp.status_code, 200, f"Failed scenario: {sc}")
            self.assertTrue(resp.json()["hmac_verified"])

        regs = self.client.get("/api/v1/registers").json()["registers"]
        self.assertEqual(len(regs), 3)
        self.assertEqual(regs[0]["register_id"], "kassa-1")
        self.assertGreaterEqual(regs[0]["bypass_count"], 1)

        tg_cfg = self.client.post(
            "/api/v1/telegram/config",
            json={"chat_id": "-100123456", "enabled": True},
        )
        self.assertEqual(tg_cfg.status_code, 200)
        tg_test = self.client.post("/api/v1/telegram/test")
        self.assertEqual(tg_test.status_code, 200)
        tg_logs = self.client.get("/api/v1/telegram/logs").json()["items"]
        self.assertGreaterEqual(len(tg_logs), 1)


if __name__ == "__main__":
    unittest.main()
