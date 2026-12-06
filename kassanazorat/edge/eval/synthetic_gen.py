"""Procedural synthetic training data generator (strictly labeled synthetic=True)."""

import json
from pathlib import Path
from typing import Dict, List

import cv2
import numpy as np


def generate_synthetic_dataset(out_dir: str, count: int = 5) -> Dict[str, object]:
    root = Path(out_dir)
    root.mkdir(parents=True, exist_ok=True)
    manifest: List[Dict[str, object]] = []

    for i in range(count):
        frame = np.full((360, 640, 3), 55 + (i * 5) % 40, dtype=np.uint8)
        # Procedural item inside red zone (400..470, 150..210)
        cv2.rectangle(frame, (400 + i * 4, 150), (465 + i * 4, 210), (235, 235, 235), -1)
        img_name = f"synthetic_sample_{i}.jpg"
        cv2.imwrite(str(root / img_name), frame)
        manifest.append(
            {
                "file": img_name,
                "label": "bypass_scan",
                "synthetic": True,
                "tag": "SINTETIK",
            }
        )

    (root / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return {"generated": count, "synthetic": True, "tag": "SINTETIK", "out_dir": str(root)}
