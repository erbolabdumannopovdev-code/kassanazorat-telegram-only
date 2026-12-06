import hashlib
import hmac
import os
import tempfile
import time
import unittest

from fastapi.testclient import TestClient

from backend.config import Settings
from backend.database import get_conn, init_db
from backend.main import app
from backend.seed import seed_all
from backend.services.email_sender import ConsoleEmailSender, HttpApiEmailSender, get_email_sender


class TestAuthFullSecurity(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        os.environ["DEMO_SEED_PASSWORD"] = "OwnerPass123!"
        os.environ["KASSANAZORAT_DB_PATH"] = os.path.join(self.tmp_dir.name, "auth_full.db")
        os.environ["APP_ENV"] = "development"
        os.environ["APP_MODE"] = "demo"
        init_db()
        seed_all(print_credentials=False)
        self.client = TestClient(app)

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_auth_pages_served_and_security_headers(self):
        for route in ["/register", "/login", "/verify-email", "/forgot-password", "/reset-password", "/accept-invite", "/account"]:
            r = self.client.get(route)
            self.assertEqual(r.status_code, 200, route)
            self.assertEqual(r.headers.get("X-Content-Type-Options"), "nosniff")
            self.assertEqual(r.headers.get("X-Frame-Options"), "DENY")

    def test_register_weak_password_duplicate_anti_enum_and_verify(self):
        r_weak = self.client.post(
            "/api/v2/auth/register",
            json={
                "full_name": "Ali Valiyev",
                "email": "ali@example.uz",
                "password": "password123",
                "organization_name": "Ali Market",
                "store_type": "minimarket",
                "terms_accepted": True,
            },
        )
        self.assertEqual(r_weak.status_code, 400)

        r_ok = self.client.post(
            "/api/v2/auth/register",
            json={
                "full_name": "Ali Valiyev",
                "email": "ali@example.uz",
                "password": "StrongPass!2026",
                "organization_name": "Ali Market",
                "store_type": "minimarket",
                "terms_accepted": True,
            },
        )
        self.assertEqual(r_ok.status_code, 200, r_ok.text)
        tok = r_ok.json()["dev_verify_token"]

        # Duplicate email must not disclose existence
        r_dup = self.client.post(
            "/api/v2/auth/register",
            json={
                "full_name": "Ali Clone",
                "email": "ali@example.uz",
                "password": "StrongPass!2026",
                "organization_name": "Clone Market",
                "store_type": "minimarket",
                "terms_accepted": True,
            },
        )
        self.assertEqual(r_dup.status_code, 200)
        self.assertNotIn("dev_verify_token", r_dup.json())

        # Verify email once, second time must fail
        r_v1 = self.client.post("/api/v2/auth/verify-email", json={"token": tok})
        self.assertEqual(r_v1.status_code, 200)
        r_v2 = self.client.post("/api/v2/auth/verify-email", json={"token": tok})
        self.assertEqual(r_v2.status_code, 400)

    def test_login_lockout_refresh_rotation_and_reuse_detection(self):
        # 5 failed logins -> 429 lockout
        for i in range(4):
            r_fail = self.client.post("/api/v2/auth/login-v2", json={"identifier": "owner@kassanazorat.uz", "password": "WrongPassword1!"})
            self.assertEqual(r_fail.status_code, 401)
        r_lock = self.client.post("/api/v2/auth/login-v2", json={"identifier": "owner@kassanazorat.uz", "password": "WrongPassword1!"})
        self.assertEqual(r_lock.status_code, 429)

        # Clear lockout to test valid login + refresh rotation + reuse detection
        with get_conn() as conn:
            conn.execute("DELETE FROM auth_lockouts")

        r_ok = self.client.post(
            "/api/v2/auth/login-v2",
            json={"identifier": "owner@kassanazorat.uz", "password": "OwnerPass123!", "remember_me": True},
        )
        self.assertEqual(r_ok.status_code, 200, r_ok.text)
        old_refresh = self.client.cookies.get("kn_refresh")
        csrf_tok = r_ok.json()["csrf_token"]
        self.assertIsNotNone(old_refresh)

        # Rotate once
        r_ref = self.client.post("/api/v2/auth/refresh-v2", headers={"X-CSRF-Token": csrf_tok})
        self.assertEqual(r_ref.status_code, 200, r_ref.text)
        new_refresh = self.client.cookies.get("kn_refresh")
        self.assertNotEqual(old_refresh, new_refresh)

        # Replay OLD refresh token -> reuse detection revokes family!
        self.client.cookies.set("kn_refresh", old_refresh)
        r_reuse = self.client.post("/api/v2/auth/refresh-v2")
        self.assertEqual(r_reuse.status_code, 401)
        self.assertIn("qayta ishlatish", r_reuse.json()["error"]["message"])

    def test_password_reset_revokes_sessions_and_2fa_backup(self):
        r_login = self.client.post("/api/v2/auth/login-v2", json={"identifier": "owner@kassanazorat.uz", "password": "OwnerPass123!"})
        hdrs = {"Authorization": f"Bearer {r_login.json()['access_token']}"}

        # Enable & confirm 2FA
        r_2fa = self.client.post("/api/v2/auth/2fa/enable", headers=hdrs)
        self.assertEqual(r_2fa.status_code, 200)
        secret = r_2fa.json()["secret"]
        from backend.routers.reliability_security import _compute_totp as _totp_code
        r_conf = self.client.post("/api/v2/auth/2fa/confirm", headers=hdrs, json={"code": _totp_code(secret)})
        self.assertEqual(r_conf.status_code, 200)
        backup_code = r_conf.json()["backup_codes"][0]

        # Login using backup code
        r_b_login = self.client.post(
            "/api/v2/auth/login-v2",
            json={"identifier": "owner@kassanazorat.uz", "password": "OwnerPass123!", "totp_code": backup_code},
        )
        self.assertEqual(r_b_login.status_code, 200, r_b_login.text)

        # Forgot & reset password -> must revoke all sessions
        r_fp = self.client.post("/api/v2/auth/forgot-password", json={"identifier": "owner@kassanazorat.uz"})
        reset_tok = r_fp.json()["dev_reset_token"]
        r_rp = self.client.post("/api/v2/auth/reset-password", json={"token": reset_tok, "new_password": "NewStrongPass!2026"})
        self.assertEqual(r_rp.status_code, 200)

        r_sess = self.client.get("/api/v2/auth/sessions", headers=hdrs)
        self.assertEqual(len(r_sess.json()["items"]), 0)

    def test_team_invite_org_isolation_last_owner_and_telegram_widget(self):
        r_login = self.client.post("/api/v2/auth/login-v2", json={"identifier": "owner@kassanazorat.uz", "password": "OwnerPass123!"})
        hdrs = {"Authorization": f"Bearer {r_login.json()['access_token']}"}
        owner_id = r_login.json()["user"]["id"]

        # Cannot delete last owner
        r_del_owner = self.client.delete(f"/api/v2/team/members/{owner_id}", headers=hdrs)
        self.assertEqual(r_del_owner.status_code, 400)

        # Invite cashier & accept
        r_inv = self.client.post("/api/v2/team/invite", headers=hdrs, json={"email": "kassir1@store.uz", "role": "cashier"})
        self.assertEqual(r_inv.status_code, 200)
        inv_tok = r_inv.json()["dev_invite_token"]

        r_acc = self.client.post("/api/v2/team/accept-invite", json={"token": inv_tok, "full_name": "Kassir Bobur", "password": "CashierPass!2026"})
        self.assertEqual(r_acc.status_code, 200)
        self.assertEqual(r_acc.json()["role"], "cashier")

        # Register Org B and verify Org B cannot access Org A members
        self.client.post(
            "/api/v2/auth/register",
            json={
                "full_name": "Org B Owner",
                "email": "orgb@store.uz",
                "password": "StrongOrgB!2026",
                "organization_name": "Org B",
                "store_type": "dorixona",
                "terms_accepted": True,
            },
        )
        r_b_login = self.client.post("/api/v2/auth/login-v2", json={"identifier": "orgb@store.uz", "password": "StrongOrgB!2026"})
        hdrs_b = {"Authorization": f"Bearer {r_b_login.json()['access_token']}"}
        r_b_del = self.client.delete(f"/api/v2/team/members/{owner_id}", headers=hdrs_b)
        self.assertEqual(r_b_del.status_code, 404)

        # Telegram Login Widget HMAC check
        os.environ["TELEGRAM_BOT_TOKEN"] = "123456:TESTTOKEN"
        auth_date = int(time.time())
        check_str = f"auth_date={auth_date}\nfirst_name=Erbol\nid=7125539754"
        sec_key = hashlib.sha256(b"123456:TESTTOKEN").digest()
        sig = hmac.new(sec_key, check_str.encode("utf-8"), hashlib.sha256).hexdigest()
        r_tg = self.client.post("/api/v2/auth/telegram-widget", json={"id": 7125539754, "first_name": "Erbol", "auth_date": auth_date, "hash": sig})
        self.assertEqual(r_tg.status_code, 200, r_tg.text)

    def test_email_sender_and_production_verification_gate(self):
        os.environ["EMAIL_API_KEY"] = ""
        os.environ["APP_ENV"] = "development"
        self.assertIsInstance(get_email_sender(), ConsoleEmailSender)

        os.environ["EMAIL_PROVIDER"] = "resend"
        os.environ["EMAIL_API_KEY"] = "re_test_123"
        self.assertIsInstance(get_email_sender(), HttpApiEmailSender)

        os.environ["APP_ENV"] = "production"
        os.environ["APP_MODE"] = "production"
        os.environ["EMAIL_API_KEY"] = ""
        os.environ["TELEGRAM_BOT_TOKEN"] = ""
        s = Settings(app_env="production", app_mode="production", jwt_secret_key="prod-secret-key-32-chars-minimum", encryption_key="prod-fernet-key-32-chars-minimum")
        with self.assertRaises(RuntimeError):
            s.validate_production_safety()
