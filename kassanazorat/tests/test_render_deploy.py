import os
import unittest
from pathlib import Path

import yaml

from backend.config import Settings, normalize_database_url
from backend.services.telegram import setup_telegram_webhook


class TestRenderDeploymentReadiness(unittest.TestCase):
    def test_normalize_database_url(self):
        self.assertEqual(
            normalize_database_url("postgres://u:p@host:5432/db"),
            "postgresql+psycopg://u:p@host:5432/db",
        )
        self.assertEqual(
            normalize_database_url("postgresql://u:p@host:5432/db"),
            "postgresql+psycopg://u:p@host:5432/db",
        )
        self.assertEqual(
            normalize_database_url("postgresql://u:p@host:5432/db", driver="asyncpg"),
            "postgresql+asyncpg://u:p@host:5432/db",
        )
        self.assertEqual(
            normalize_database_url("sqlite:///./data/kassanazorat.db"),
            "sqlite:///./data/kassanazorat.db",
        )

    def test_startup_required_env_lists_missing_names_without_values(self):
        old_env = os.environ.copy()
        try:
            os.environ["APP_ENV"] = "production"
            os.environ["DATABASE_URL"] = ""
            os.environ["JWT_SECRET"] = ""
            os.environ["JWT_SECRET_KEY"] = ""
            os.environ["DEVICE_HMAC_SECRET"] = ""
            os.environ["ENCRYPTION_KEY"] = ""
            s = Settings(app_env="production", app_mode="production")
            with self.assertRaises(RuntimeError) as ctx:
                s.validate_required_env()
            msg = str(ctx.exception)
            for key in ["DATABASE_URL", "JWT_SECRET", "DEVICE_HMAC_SECRET", "ENCRYPTION_KEY"]:
                self.assertIn(key, msg)
        finally:
            os.environ.clear()
            os.environ.update(old_env)

    def test_telegram_webhook_setup_helper(self):
        skipped = setup_telegram_webhook("", "https://app.onrender.com")
        self.assertFalse(skipped["configured"])

        called = {}

        class FakeResp:
            status_code = 200

        def fake_post(url, json=None, timeout=5):
            called["url"] = url
            called["json"] = json
            return FakeResp()

        res = setup_telegram_webhook("123:ABC", "https://kassanazorat.onrender.com/", http_post=fake_post)
        self.assertTrue(res["configured"])
        self.assertEqual(called["json"]["url"], "https://kassanazorat.onrender.com/api/v2/telegram/webhook")

    def test_render_yaml_and_gitignore(self):
        ry = yaml.safe_load(Path("render.yaml").read_text(encoding="utf-8"))
        services = {s["name"]: s for s in ry["services"]}
        self.assertIn("kassanazorat-backend", services)
        self.assertIn("kassanazorat-web", services)
        be = services["kassanazorat-backend"]
        self.assertEqual(be["healthCheckPath"], "/health")
        env_map = {e["key"]: e for e in be["envVars"]}
        for sec in ["DATABASE_URL", "JWT_SECRET", "DEVICE_HMAC_SECRET", "ENCRYPTION_KEY", "TELEGRAM_BOT_TOKEN"]:
            self.assertEqual(env_map[sec].get("sync"), False)

        gi = Path(".gitignore").read_text(encoding="utf-8")
        for pat in [".env", "*.pem", "*.key"]:
            self.assertIn(pat, gi)

    def test_telegram_start_generates_otp(self):
        from fastapi.testclient import TestClient
        from backend.main import app
        with TestClient(app) as client:
            r = client.post("/api/v2/telegram/webhook", json={"message": {"text": "/start", "chat": {"id": 7125539754}}})
            self.assertEqual(r.status_code, 200, r.text)
            self.assertEqual(r.json()["command"], "/start")
            self.assertIn("tasdiqlash kodingiz:", r.json()["reply"])
