import os
import tempfile
import unittest
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient

from backend.database import init_db
from backend.main import app
from edge.client import EdgeEventClient
from edge.config import load_edge_config
from edge.eval.benchmark import run_benchmark
from edge.eval.evaluate import evaluate_dataset
from edge.eval.quantize_onnx import quantize_model
from edge.eval.regression_test import run_regression
from edge.health import DeviceHealthMonitor
from edge.privacy import prepare_evidence
from edge.state_machine import TrackObservation, ZoneStateMachine, point_in_polygon
from edge.tracker import CentroidTracker


class TestEdgeV2(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        os.environ["KASSANAZORAT_DB_PATH"] = os.path.join(self.tmp_dir.name, "edge_v2.db")
        init_db()
        self.cfg = load_edge_config("edge/config.example.yaml")

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_yaml_config_and_hash(self):
        self.assertEqual(self.cfg.device_id, "edge-tashkent-01")
        self.assertFalse(self.cfg.privacy.send_thumbnail)
        self.assertEqual(len(self.cfg.config_hash), 8)

    def test_pure_state_machine_and_polygon(self):
        green = [(100, 100), (200, 100), (200, 200), (100, 200)]
        red = [(300, 100), (400, 100), (400, 200), (300, 200)]
        self.assertTrue(point_in_polygon((150, 150), green))
        self.assertFalse(point_in_polygon((350, 150), green))

        sm = ZoneStateMachine(green, red, scan_window_seconds=3.0, debounce_seconds=2.5)
        # Track 1: green -> red within 1s => normal scan (no alert)
        self.assertEqual(sm.update([TrackObservation(1, (150, 150))], ts_sec=1.0), [])
        self.assertEqual(sm.update([TrackObservation(1, (350, 150))], ts_sec=2.0), [])

        # Track 2: bypass directly into red after scan window => bypass_scan
        evs = sm.update([TrackObservation(2, (350, 150), confidence=0.88)], ts_sec=6.0)
        self.assertEqual(len(evs), 1)
        self.assertEqual(evs[0].event_type, "bypass_scan")

        # Track 3: within debounce_seconds (6.0 + 1.0 < 8.5) => suppressed
        evs_debounced = sm.update([TrackObservation(3, (350, 150))], ts_sec=7.0)
        self.assertEqual(evs_debounced, [])

    def test_tracker_health_and_privacy(self):
        tracker = CentroidTracker()
        objs1 = tracker.update([(10, 10, 50, 50)])
        self.assertEqual(len(objs1), 1)
        objs2 = tracker.update([(15, 15, 55, 55)])
        self.assertEqual(list(objs1.keys()), list(objs2.keys()))

        hm = DeviceHealthMonitor(self.cfg)
        self.assertEqual(hm.check_frame(None, 1.0, 15.0)["issue"], "camera_disconnected")
        dark = np.zeros((360, 640, 3), dtype=np.uint8)
        self.assertTrue(hm.check_frame(dark, 15.0, 15.0)["issue"].startswith("low_light"))

        bright = np.full((360, 640, 3), 120, dtype=np.uint8)
        ev_off = prepare_evidence(bright, send_thumbnail=False)
        self.assertIsNone(ev_off["thumbnail_b64"])
        ev_on = prepare_evidence(bright, send_thumbnail=True, blur_faces=True)
        self.assertTrue(len(ev_on["thumbnail_b64"]) > 20)
        self.assertTrue(ev_on["blurred"])

    def test_sqlite_offline_queue_and_e2e_ingest_v2(self):
        db_q = Path(self.tmp_dir.name) / "edge_queue.db"
        client = EdgeEventClient(self.cfg, offline_db_path=db_q)
        ev = client.build_event("queue_long", 0.9, [], queue_count=6)

        # Offline enqueue -> flush to /ingest/events
        client.enqueue_offline(ev, attempts=0)
        self.assertEqual(client.queue_size(), 1)

        http_client = TestClient(app)
        flushed = client.flush_offline_queue(client=http_client, force=True)
        self.assertEqual(flushed, 1)
        self.assertEqual(client.queue_size(), 0)

    def test_eval_regression_benchmark_and_quantize(self):
        eval_res = evaluate_dataset(os.path.join(self.tmp_dir.name, "nonexistent"))
        self.assertEqual(eval_res["status"], "o'lchanmagan")

        reg_res = run_regression()
        self.assertEqual(reg_res["status"], "ok")

        bench_res = run_benchmark(num_frames=5)
        self.assertEqual(bench_res["results"][1]["fps"], "o'lchanmagan")

        q_res = quantize_model("nonexistent.onnx", "out.onnx")
        self.assertEqual(q_res["accuracy_drop"], "o'lchanmagan")


if __name__ == "__main__":
    unittest.main()
