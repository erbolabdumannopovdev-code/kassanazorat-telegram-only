import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from backend.database import get_conn, init_db
from backend.main import app
from backend.routers import promo_billing
from backend.seed import seed_all


class TestPromoSystem(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        os.environ["DEMO_SEED_PASSWORD"] = "OwnerPass123!"
        os.environ["KASSANAZORAT_DB_PATH"] = os.path.join(self.tmp_dir.name, "promo_test.db")
        os.environ["OWNER_EMAIL"] = "owner@kassanazorat.uz"
        os.environ["PROMO_SEED_CODE"] = "erboloka"
        promo_billing._failed_attempts.clear()
        promo_billing._locked_until.clear()
        init_db()
        seed_all(print_credentials=False)
        self.client = TestClient(app)

        self.owner_token = self.client.post(
            "/api/v2/auth/login", json={"email": "owner@kassanazorat.uz", "password": "OwnerPass123!"}
        ).json()["access_token"]
        self.mgr_token = self.client.post(
            "/api/v2/auth/login", json={"email": "manager@kassanazorat.uz", "password": "OwnerPass123!"}
        ).json()["access_token"]

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_seed_promo_security_and_no_leak_in_web_or_readme(self):
        secret = "erboloka"
        for f in list(Path("web").rglob("*")) + [Path("README.md")]:
            if f.is_file():
                self.assertNotIn(secret, f.read_text(encoding="utf-8").lower())

        with get_conn() as conn:
            rows = conn.execute("SELECT * FROM promo_codes").fetchall()
            self.assertEqual(len(rows), 1)
            self.assertNotEqual(rows[0]["code_hash"], secret)
            self.assertEqual(rows[0]["label"], "INTERNAL_TEST")

    def test_wrong_email_apply_reuse_and_mrr_exclusion(self):
        # 1. Wrong email (manager) -> 403
        r_wrong = self.client.post(
            "/api/v2/billing/promo/apply",
            json={"code": "erboloka", "registers_count": 3},
            headers={"Authorization": f"Bearer {self.mgr_token}"},
        )
        self.assertEqual(r_wrong.status_code, 403)

        # 2. Owner applies -> 100% discount skips payment, Chain + INTERNAL_TEST
        r_ok = self.client.post(
            "/api/v2/billing/promo/apply",
            json={"code": "erboloka", "registers_count": 5},
            headers={"Authorization": f"Bearer {self.owner_token}"},
        )
        self.assertEqual(r_ok.status_code, 200)
        d = r_ok.json()
        self.assertTrue(d["payment_skipped"])
        self.assertEqual(d["display_badge"], "Chain, INTERNAL_TEST")
        self.assertEqual(d["status"], "active")

        # 3. Audit log records action without plaintext code
        audit = self.client.get("/api/v2/audit-log", headers={"Authorization": f"Bearer {self.owner_token}"}).json()["items"]
        self.assertTrue(any(a["action"] == "apply_promo_code" for a in audit))
        self.assertNotIn("erboloka", str(audit))

        # 4. Excluded from Super-Admin MRR
        overview = self.client.get("/api/v2/superadmin/overview", headers={"Authorization": f"Bearer {self.owner_token}"}).json()
        self.assertEqual(overview["mrr_uzs"], 0.0)

        # 5. Second-time reuse -> 409
        r_dup = self.client.post(
            "/api/v2/billing/promo/apply",
            json={"code": "erboloka", "registers_count": 3},
            headers={"Authorization": f"Bearer {self.owner_token}"},
        )
        self.assertEqual(r_dup.status_code, 409)

    def test_expired_promo_and_only_owner_creates(self):
        # Manager cannot create promo -> 403
        r_m = self.client.post(
            "/api/v2/billing/promo/create",
            json={"code": "MGRTEST", "plan": "pro", "discount_percent": 50},
            headers={"Authorization": f"Bearer {self.mgr_token}"},
        )
        self.assertEqual(r_m.status_code, 403)

        # Owner creates promo, then expire it in DB -> 400
        r_c = self.client.post(
            "/api/v2/billing/promo/create",
            json={"code": "EXPIRED50", "plan": "pro", "discount_percent": 50, "expires_days": 10},
            headers={"Authorization": f"Bearer {self.owner_token}"},
        )
        self.assertEqual(r_c.status_code, 200)
        past = (datetime.now(timezone.utc) - timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
        with get_conn() as conn:
            conn.execute("UPDATE promo_codes SET expires_at = ? WHERE id = ?", (past, r_c.json()["id"]))

        r_exp = self.client.post(
            "/api/v2/billing/promo/validate",
            json={"code": "EXPIRED50", "registers_count": 1},
            headers={"Authorization": f"Bearer {self.owner_token}"},
        )
        self.assertEqual(r_exp.status_code, 400)

    def test_rate_limit_lockout_on_wrong_attempts(self):
        for _ in range(5):
            r = self.client.post(
                "/api/v2/billing/promo/validate",
                json={"code": "WRONG_CODE", "registers_count": 1},
                headers={"Authorization": f"Bearer {self.owner_token}"},
            )
            self.assertEqual(r.status_code, 404)

        r_locked = self.client.post(
            "/api/v2/billing/promo/validate",
            json={"code": "erboloka", "registers_count": 1},
            headers={"Authorization": f"Bearer {self.owner_token}"},
        )
        self.assertEqual(r_locked.status_code, 429)


if __name__ == "__main__":
    unittest.main()
