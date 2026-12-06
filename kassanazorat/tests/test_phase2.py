import json
import os
import tempfile
import unittest
import uuid
from datetime import datetime, timedelta, timezone

import numpy as np
from fastapi.testclient import TestClient

from backend.database import init_db
from backend.main import app
from backend.pos.anomalies import compute_inventory_shrinkage, detect_cashier_pos_anomalies
from backend.routers.reliability_security import _compute_totp
from backend.security import compute_hmac_signature
from backend.seed import seed_all
from edge.audio_beep import ScannerBeepDetector
from edge.calibration import detect_camera_tamper, suggest_zones
from edge.eval.active_learning import evaluate_shadow_mode, retrain_threshold_model
from edge.eval.synthetic_gen import generate_synthetic_dataset
from edge.explainable_score import compute_explainable_confidence
from edge.plugins import MediaPipeHandsPlugin


class TestPhase2EdgeAndML(unittest.TestCase):
    def test_audio_beep_fft_detector(self):
        det = ScannerBeepDetector(enabled=True, sample_rate=16000)
        t = np.linspace(0, 0.1, 1600, endpoint=False)
        beep_pcm = np.sin(2 * np.pi * 2800.0 * t)
        res_yes = det.detect_beep(beep_pcm)
        self.assertTrue(res_yes["beep_detected"])
        self.assertGreater(res_yes["peak_hz"], 2500.0)

        low_pcm = np.sin(2 * np.pi * 200.0 * t)
        res_no = det.detect_beep(low_pcm)
        self.assertFalse(res_no["beep_detected"])

    def test_explainable_score_hands_tamper_and_active_learning(self):
        exp = compute_explainable_confidence(
            zone_bypassed=True, beep_detected=False, beep_enabled=True, hand_passed_green=False, pos_receipt_matched=False
        )
        self.assertGreater(exp["total_confidence"], 0.9)
        self.assertEqual(len(exp["factors"]), 4)

        zones = suggest_zones(640, 360)
        self.assertEqual(len(zones["green_polygon"]), 4)
        dark = np.zeros((360, 640, 3), dtype=np.uint8)
        self.assertTrue(detect_camera_tamper(dark)["tampered"])

        plugin = MediaPipeHandsPlugin()
        self.assertIsInstance(plugin.hand_passed_scanner(dark, zones["green_polygon"]), bool)

        shadow = evaluate_shadow_mode([True, False, True], [True, True, True], [True, True, True])
        self.assertTrue(shadow["promote_to_canary"])
        self.assertEqual(retrain_threshold_model([])["status"], "o'lchanmagan")

        with tempfile.TemporaryDirectory() as td:
            syn = generate_synthetic_dataset(td, count=2)
            self.assertEqual(syn["tag"], "SINTETIK")


class TestPhase2BackendModules(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        os.environ["DEMO_SEED_PASSWORD"] = "OwnerPass123!"
        os.environ["KASSANAZORAT_DB_PATH"] = os.path.join(self.tmp_dir.name, "phase2.db")
        init_db()
        seed_all(print_credentials=False)
        self.client = TestClient(app)
        login = self.client.post("/api/v2/auth/login", json={"email": "owner@kassanazorat.uz", "password": "OwnerPass123!"}).json()
        self.hdrs = {"Authorization": f"Bearer {login['access_token']}"}

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_stage_d_fairness_motivation_consent_and_legal(self):
        ev_id = self.client.get("/api/v2/events").json()["items"][0]["event_id"]
        r_app = self.client.post(
            "/api/v2/cashiers/appeals",
            json={"event_id": ev_id, "cashier_id": "csh-01", "cashier_comment": "Xaridor sumkasini o'zi qo'ydi"},
        )
        self.assertEqual(r_app.status_code, 200)
        self.assertEqual(r_app.json()["warning"], "signal isbot emas")
        aid = r_app.json()["id"]

        r_dec = self.client.post(
            f"/api/v2/cashiers/appeals/{aid}/decide",
            json={"owner_decision": "tushunmovchilik", "owner_comment": "Tekshirildi"},
            headers=self.hdrs,
        )
        self.assertEqual(r_dec.status_code, 200)

        r_mot = self.client.post(
            "/api/v2/cashiers/motivation/configure",
            json={"cashier_id": "csh-01", "clean_shifts_delta": 3, "bonus_per_clean_shift_uzs": 50000},
            headers=self.hdrs,
        )
        self.assertEqual(r_mot.status_code, 200)
        self.assertEqual(r_mot.json()["total_bonus_uzs"], 150000.0)

        r_con = self.client.post(
            "/api/v2/legal/consents",
            json={"cashier_id": "csh-01", "signed_name": "Sintetik Kassir A"},
        )
        self.assertEqual(r_con.status_code, 200)
        self.assertIn("Yuridik maslahat emas", self.client.get("/api/v2/legal/templates").json()["legal_disclaimer"])

    def test_stage_b_pos_only_lite_anomalies_and_inventory(self):
        anomalies = detect_cashier_pos_anomalies({"csh-1": 2, "csh-2": 2, "csh-3": 1, "csh-4": 14})
        self.assertEqual(len(anomalies), 1)
        self.assertEqual(anomalies[0]["cashier_id"], "csh-4")
        self.assertEqual(anomalies[0]["warning"], "signal isbot emas")

        r_lite = self.client.post(
            "/api/v2/pos/lite/analyze",
            json={"metric_label": "bekor qilingan chek", "cashier_counts": {"csh-1": 1, "csh-2": 1, "csh-3": 12}},
            headers=self.hdrs,
        )
        self.assertEqual(r_lite.status_code, 200)

        shrink = compute_inventory_shrinkage([{"sku": "S1", "name": "Sut", "expected_qty": 10, "actual_qty": 8, "unit_price_uzs": 12000}])
        self.assertEqual(shrink["total_shrinkage_uzs"], 24000.0)

    def test_stage_f_e_c_g_h_flows(self):
        # F & E: Onboarding, tickets, miniapp, partners, referrals, OTA, hardware
        self.assertEqual(self.client.get("/api/v2/onboarding/status", headers=self.hdrs).status_code, 200)
        self.assertEqual(self.client.post("/api/v2/tickets", json={"title": "Kamera", "message": "RTSP test"}, headers=self.hdrs).status_code, 200)
        self.assertEqual(self.client.get("/api/v2/telegram/miniapp/events").status_code, 200)
        prt = self.client.post("/api/v2/partners", json={"name": "TechPartner", "brand_name": "SafePOS"}, headers=self.hdrs).json()
        self.assertEqual(self.client.post("/api/v2/referrals", json={"referred_store_name": "Yangi Market", "referral_code": prt["referral_code"]}, headers=self.hdrs).status_code, 200)
        ota = self.client.post("/api/v2/fleet/ota", json={"version": "2.1.0", "artifact_hash": "abcdef123456"}, headers=self.hdrs).json()
        self.assertEqual(self.client.post(f"/api/v2/fleet/ota/{ota['id']}/rollback", headers=self.hdrs).json()["status"], "rolled_back")
        self.assertEqual(self.client.get("/api/v2/hardware-kits").json()["kits"][0]["price_status"], "taxminiy")

        # C & G: BI, NL-SQL, pharmacy, superadmin, pilot PDF, billing sandbox webhook
        self.assertEqual(self.client.get("/api/v2/bi/queue-forecast", headers=self.hdrs).status_code, 200)
        self.assertEqual(self.client.get("/api/v2/bi/weekly-summary", headers=self.hdrs).status_code, 200)
        nl = self.client.post("/api/v2/bi/nl-query", json={"question": "qaysi kassada navbat ko'p?"}, headers=self.hdrs).json()
        self.assertTrue(nl["sql_readonly"].startswith("SELECT"))
        self.assertFalse(self.client.get("/api/v2/bi/benchmark", headers=self.hdrs).json()["available"])
        self.client.post("/api/v2/pharmacy/rules", json={"drug_name": "Tramadol", "controlled_substance": True}, headers=self.hdrs)
        self.assertEqual(len(self.client.post("/api/v2/pharmacy/check-receipt", json={"items": ["Tramadol 50mg"]}, headers=self.hdrs).json()["flagged_items"]), 1)
        self.assertEqual(self.client.get("/api/v2/superadmin/overview", headers=self.hdrs).status_code, 200)
        self.assertTrue(self.client.get("/api/v2/reports/pilot-result.pdf", headers=self.hdrs).content.startswith(b"%PDF"))

        # H: Audit chain, 2FA TOTP, backup, SLO, chaos clock skew
        self.assertTrue(self.client.get("/api/v2/security/audit-verify", headers=self.hdrs).json()["valid"])
        tfa = self.client.post("/api/v2/security/2fa/setup", headers=self.hdrs).json()
        code = _compute_totp(tfa["secret_base32"])
        self.assertTrue(self.client.post("/api/v2/security/2fa/verify", json={"code": code}, headers=self.hdrs).json()["enabled"])
        self.assertEqual(self.client.post("/api/v2/ops/backup", headers=self.hdrs).json()["integrity_check"], "ok")
        self.assertEqual(self.client.get("/api/v2/ops/slo").json()["measured"]["edge_uptime_pct"], "o'lchanmagan")


if __name__ == "__main__":
    unittest.main()
