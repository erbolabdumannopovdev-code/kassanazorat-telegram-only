import json
import os
import re
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from backend.config import settings
from backend.database import get_conn, init_db
from backend.main import app
from backend.seed import seed_all


class TestDemoAndProductionModes(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        os.environ["KASSANAZORAT_DB_PATH"] = os.path.join(self.tmp_dir.name, "modes.db")
        os.environ["APP_MODE"] = "demo"
        os.environ["APP_ENV"] = "development"
        os.environ.pop("DEMO_SEED_PASSWORD", None)
        init_db()
        seed_all(print_credentials=False)
        self.client = TestClient(app)

    def tearDown(self):
        os.environ["APP_MODE"] = "demo"
        os.environ["APP_ENV"] = "development"
        self.tmp_dir.cleanup()

    def test_demo_mode_full_access_all_7_roles_and_reset(self):
        feat = self.client.get("/api/v2/features?plan_code=starter").json()
        self.assertEqual(feat["app_mode"], "demo")
        self.assertTrue(all(feat["feature_flags"].values()))

        for role in ("owner", "manager", "auditor", "viewer", "super-admin", "partner", "cashier"):
            r = self.client.post(f"/api/v2/auth/demo-login?role={role}")
            self.assertEqual(r.status_code, 200, f"Demo login failed for {role}")
            self.assertEqual(r.json()["user"]["role"], role)

        # Even in demo mode, viewer RBAC isolation holds
        v_tok = self.client.post("/api/v2/auth/demo-login?role=viewer").json()["access_token"]
        self.assertEqual(
            self.client.put("/api/v2/settings", json={"retention_days": 15}, headers={"Authorization": f"Bearer {v_tok}"}).status_code,
            403,
        )

        # Demo reset
        r_rst = self.client.post("/api/v2/demo/reset")
        self.assertEqual(r_rst.status_code, 200)
        self.assertEqual(r_rst.json()["status"], "reset_ok")

    def test_production_mode_blocks_demo_and_restricts_flags(self):
        os.environ["APP_MODE"] = "production"
        feat_starter = self.client.get("/api/v2/features?plan_code=starter").json()
        self.assertEqual(feat_starter["app_mode"], "production")
        self.assertFalse(feat_starter["feature_flags"]["admin_panel"])

        self.assertEqual(self.client.post("/api/v2/auth/demo-login?role=owner").status_code, 403)
        self.assertEqual(self.client.post("/api/v2/demo/reset").status_code, 403)

        # Safety guard: APP_ENV=production + APP_MODE=demo raises RuntimeError
        os.environ["APP_ENV"] = "production"
        os.environ["APP_MODE"] = "demo"
        with self.assertRaises(RuntimeError):
            settings.validate_production_safety()

    def test_i18n_keys_parity_uz_ru_en(self):
        text = Path("web/i18n.js").read_text(encoding="utf-8")
        uz_keys = set(re.findall(r"^\s+([a-z0-9_]+):", text.split("uz:")[1].split("ru:")[0], re.M))
        ru_keys = set(re.findall(r"^\s+([a-z0-9_]+):", text.split("ru:")[1].split("en:")[0], re.M))
        en_keys = set(re.findall(r"^\s+([a-z0-9_]+):", text.split("en:")[1], re.M))
        self.assertEqual(uz_keys, ru_keys)
        self.assertEqual(uz_keys, en_keys)


if __name__ == "__main__":
    unittest.main()
