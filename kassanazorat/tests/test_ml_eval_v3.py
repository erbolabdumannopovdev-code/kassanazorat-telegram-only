import tempfile
import unittest
from pathlib import Path

import numpy as np

from edge.calibration import QuietCalibrationMode, check_auto_exposure
from edge.eval.benchmark import run_benchmark
from edge.tracker import ByteTracker
from eval.annotator import save_ground_truth_yaml
from eval.error_analysis import analyze_errors, run_ablation_study
from eval.metrics import compute_detection_metrics, inter_annotator_agreement
from eval.report_gen import generate_eval_reports
from eval.split import assert_no_store_leakage, split_by_store
from ml.registry import CanaryRollout, ModelRegistry, ShadowRunner, compute_data_hash, detect_drift
from ml.train_custom_detector import check_training_readiness
from ml.tune_params import grid_search_validation


class TestMLEvalAndEdgeV3(unittest.TestCase):
    def test_store_split_prevents_leakage(self):
        records = [{"store_id": f"s{i}", "x": i} for i in range(1, 7)]
        tr, va, te = split_by_store(records)
        assert_no_store_leakage(tr, va, te)
        self.assertTrue(len(tr) > 0 and len(va) > 0 and len(te) > 0)

        with self.assertRaises(ValueError):
            assert_no_store_leakage([{"store_id": "s1"}], [], [{"store_id": "s1"}])

    def test_metrics_wilson_ci_insufficient_and_agreement(self):
        small = compute_detection_metrics(
            [{"type": "bypass_scan", "ts_start": 10, "ts_end": 12}],
            [{"type": "bypass_scan", "ts_sec": 11}],
            total_register_hours=1.0,
            min_samples=5,
        )
        self.assertEqual(small["status"], "yetarli emas")

        gts = [{"type": "bypass_scan", "ts_start": i * 10, "ts_end": i * 10 + 2} for i in range(1, 7)]
        preds = [{"type": "bypass_scan", "ts_sec": i * 10 + 1} for i in range(1, 6)]
        res = compute_detection_metrics(gts, preds, total_register_hours=2.0, min_samples=5)
        self.assertEqual(res["status"], "o'lchangan")
        self.assertIn("precision_ci95", res)
        self.assertEqual(res["per_type"]["bypass_scan"]["tp"], 5)

        iaa = inter_annotator_agreement(gts, gts[:4])
        self.assertEqual(iaa["matched"], 4)
        self.assertGreater(iaa["agreement_pct"], 50.0)

    def test_annotator_consent_gate_error_analysis_ablation_and_report(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(ValueError):
                save_ground_truth_yaml({"store_id": "s1", "consent_verified": False, "events": []}, td)
            saved = save_ground_truth_yaml({"store_id": "s1", "consent_verified": True, "events": []}, td)
            self.assertTrue(saved.exists())

            ea = analyze_errors([{"reason_tag": "yoruglik"}, {"reason_tag": "yoruglik"}, {"reason_tag": "tosilish"}])
            self.assertEqual(ea["top_5_causes"][0]["reason_tag"], "yoruglik")

            ab = run_ablation_study([
                {"zone_sequence_ok": True, "hand_crossed_scanner": True, "beep_detected": False, "pos_receipt_found": False, "is_bypass": True},
                {"zone_sequence_ok": False, "hand_crossed_scanner": False, "beep_detected": True, "pos_receipt_found": True, "is_bypass": False},
            ])
            self.assertEqual(ab["status"], "o'lchangan")

            rep = generate_eval_reports({"status": "o'lchanmagan"}, ea, ab, out_dir=td)
            self.assertTrue(Path(rep["md_path"]).exists())
            self.assertTrue(Path(rep["pdf_path"]).exists())

    def test_bytetracker_auto_exposure_quiet_calibration_and_benchmark(self):
        bt = ByteTracker()
        out1 = bt.update([(10, 10, 50, 50, 0.8), (100, 100, 140, 140, 0.3)])
        self.assertEqual(len(out1), 1)  # only high-conf creates new track
        out2 = bt.update([(12, 12, 52, 52, 0.35)])  # low-conf matches existing track!
        self.assertEqual(len(out2), 1)

        dark = np.full((120, 160, 3), 15, dtype=np.uint8)
        self.assertEqual(check_auto_exposure(dark)["status"], "qorongu")

        qc = QuietCalibrationMode("store-1", duration_days=3)
        for i in range(12):
            qc.observe(0.6 + (i % 3) * 0.05, 110.0)
        self.assertTrue(qc.finalize_thresholds(elapsed_days=1.5)["silent_mode_active"])
        fin = qc.finalize_thresholds(elapsed_days=3.2)
        self.assertFalse(fin["silent_mode_active"])
        self.assertIn("recommended_confidence_threshold", fin)

        bm = run_benchmark(num_frames=5)
        self.assertIn("host_meets_10fps", bm)

    def test_ml_tuning_readiness_registry_shadow_canary_and_drift(self):
        tuned = grid_search_validation(
            [{"x": 1}],
            lambda recs, p: 0.85 if p["window_sec"] == 4.0 else 0.7,
            param_grid={"window_sec": [3.0, 4.0], "cooldown_sec": [8.0]},
        )
        self.assertEqual(tuned["best_params"]["window_sec"], 4.0)

        gate = check_training_readiness([{"store_id": "s1", "consent_verified": True}])
        self.assertEqual(gate["status"], "yetarli emas")

        with tempfile.TemporaryDirectory() as td:
            reg = ModelRegistry(f"{td}/reg.json")
            dh = compute_data_hash([{"id": 1}])
            reg.register_model("v1.0", dh, {"f1": 0.8}, stage="production")
            reg.register_model("v1.1", dh, {"f1": 0.7}, stage="candidate")

            sh = ShadowRunner()
            sh.compare_event("e1", True, False, 0.8, 0.4)
            self.assertEqual(sh.summary()["disagreements"], 1)

            canary = CanaryRollout(reg)
            rb = canary.evaluate_and_step("v1.1", prod_fp_rate=0.05, canary_fp_rate=0.25, prod_recall=0.85, canary_recall=0.70)
            self.assertEqual(rb["action"], "auto_rollback")
            self.assertEqual(reg.get_model("v1.1")["stage"], "rolled_back")

            dr = detect_drift([0.8, 0.82, 0.79], [0.55, 0.58, 0.52], baseline_fp_rate=0.05, current_fp_rate=0.18)
            self.assertTrue(dr["drift_detected"])
