"""Benchmark script: measures FPS, CPU, RAM, and temperature on current host; unmeasured devices stay 'o'lchanmagan'."""

import json
import os
import resource
import time
from pathlib import Path
from typing import Any

import numpy as np

from edge.config import load_edge_config
from edge.runner import EdgePipeline


def _read_cpu_temp_c() -> Any:
    for p in sorted(Path("/sys/class/thermal").glob("thermal_zone*/temp")):
        try:
            val = int(p.read_text(encoding="utf-8").strip())
            if val > 0:
                return round(val / 1000.0, 1)
        except Exception:
            continue
    return "o'lchanmagan"


def run_benchmark(num_frames: int = 25) -> dict:
    cfg = load_edge_config("edge/config.example.yaml")
    pipeline = EdgePipeline(cfg)
    frame = np.full((360, 640, 3), 80, dtype=np.uint8)

    t0 = time.perf_counter()
    cpu0 = time.process_time()
    for i in range(num_frames):
        pipeline.process_frame(frame, ts_sec=float(i) * 0.066, people_count_override=2)
    wall = max(time.perf_counter() - t0, 1e-6)
    cpu = max(time.process_time() - cpu0, 0.0)

    rss_kb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    rss_mb = round(rss_kb / 1024.0, 2)
    fps = round(num_frames / wall, 2)
    cpu_pct = round((cpu / wall) * 100.0, 1)
    temp_c = _read_cpu_temp_c()

    table = [
        {"device": "Joriy host (x86/Linux)", "fps": fps, "cpu_pct": cpu_pct, "ram_mb": rss_mb, "temp_c": temp_c},
        {"device": "Mini-PC (Intel N100)", "fps": "o'lchanmagan", "cpu_pct": "o'lchanmagan", "ram_mb": "o'lchanmagan", "temp_c": "o'lchanmagan"},
        {"device": "Raspberry Pi 5", "fps": "o'lchanmagan", "cpu_pct": "o'lchanmagan", "ram_mb": "o'lchanmagan", "temp_c": "o'lchanmagan"},
        {"device": "Jetson Nano", "fps": "o'lchanmagan", "cpu_pct": "o'lchanmagan", "ram_mb": "o'lchanmagan", "temp_c": "o'lchanmagan"},
    ]
    return {
        "frames": num_frames,
        "host_pid": os.getpid(),
        "target_fps_min": 10.0,
        "host_meets_10fps": fps >= 10.0,
        "mini_pc_note": "Mini-PC (N100) da >=10 FPS uchun: ONNX INT8 kvantlash + 640x360 resize + 15 FPS sampling tavsiya etiladi.",
        "results": table,
    }


if __name__ == "__main__":
    print(json.dumps(run_benchmark(), ensure_ascii=False, indent=2))
