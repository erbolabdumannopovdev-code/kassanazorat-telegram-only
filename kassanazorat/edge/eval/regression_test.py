"""Regression test: deterministic synthetic video sequence with expected bypass_scan and queue_long events."""

import cv2
import numpy as np

from edge.config import load_edge_config
from edge.runner import EdgePipeline


def run_regression() -> dict:
    cfg = load_edge_config("edge/config.example.yaml")
    pipeline = EdgePipeline(cfg)
    detected_types = []

    # 1. Static background warmup (3 frames)
    for i in range(3):
        frame = np.full((360, 640, 3), 50, dtype=np.uint8)
        evs = pipeline.process_frame(frame, ts_sec=float(i) * 0.2, people_count_override=1)
        detected_types.extend(e["type"] for e in evs)

    # 2. Moving item directly inside red polygon (380..480, 140..220) without green zone visit
    for step in range(4):
        frame = np.full((360, 640, 3), 50, dtype=np.uint8)
        x = 380 + step * 18
        cv2.rectangle(frame, (x, 140), (x + 65, 220), (245, 245, 245), -1)
        evs = pipeline.process_frame(frame, ts_sec=1.0 + step * 0.2, people_count_override=1)
        detected_types.extend(e["type"] for e in evs)

    # 3. Queue >= 5 check
    frame_q = np.full((360, 640, 3), 50, dtype=np.uint8)
    evs_q = pipeline.process_frame(frame_q, ts_sec=5.0, people_count_override=6)
    detected_types.extend(e["type"] for e in evs_q)

    assert "bypass_scan" in detected_types, f"Expected bypass_scan, got {detected_types}"
    assert "queue_long" in detected_types, f"Expected queue_long, got {detected_types}"
    return {"status": "ok", "detected_types": detected_types}


if __name__ == "__main__":
    print(run_regression())
