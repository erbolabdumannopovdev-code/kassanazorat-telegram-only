"""Evaluates EdgePipeline on labeled videos with ground-truth YAML. Never outputs fake numbers."""

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List

import cv2
import yaml

from edge.config import load_edge_config
from edge.runner import EdgePipeline


def evaluate_dataset(eval_dir: str, config_path: str = "edge/config.example.yaml") -> Dict[str, Any]:
    root = Path(eval_dir)
    if not root.exists():
        return {
            "status": "o'lchanmagan",
            "reason": "Yorliqlangan video papkasi topilmadi",
            "precision": "o'lchanmagan",
            "recall": "o'lchanmagan",
            "false_alarms_per_hour": "o'lchanmagan",
        }

    gt_files = sorted(root.glob("*.yaml")) + sorted(root.glob("*.yml"))
    if not gt_files:
        return {
            "status": "o'lchanmagan",
            "reason": "Ground truth YAML fayllari topilmadi",
            "precision": "o'lchanmagan",
            "recall": "o'lchanmagan",
            "false_alarms_per_hour": "o'lchanmagan",
        }

    cfg = load_edge_config(config_path)
    tp = fp = fn = 0
    total_duration_sec = 0.0
    evaluated_videos = 0

    for gt_path in gt_files:
        gt = yaml.safe_load(gt_path.read_text(encoding="utf-8")) or {}
        video_path = gt.get("video_path")
        expected: List[Dict[str, Any]] = gt.get("events", [])
        if not video_path or not Path(video_path).exists() or not expected:
            continue

        cap = cv2.VideoCapture(str(video_path))
        fps = cap.get(cv2.CAP_PROP_FPS) or cfg.camera.fps
        pipeline = EdgePipeline(cfg)
        predicted: List[Dict[str, Any]] = []
        frame_idx = 0
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            ts_sec = frame_idx / float(fps)
            for ev in pipeline.process_frame(frame, ts_sec=ts_sec, actual_fps=fps):
                if ev["type"] != "device_health":
                    predicted.append({"ts_sec": ts_sec, "type": ev["type"]})
            frame_idx += 1
        cap.release()

        total_duration_sec += frame_idx / float(fps)
        evaluated_videos += 1

        matched_pred = set()
        for exp in expected:
            hit = False
            for idx, pred in enumerate(predicted):
                if idx in matched_pred:
                    continue
                if pred["type"] == exp["type"] and (exp["ts_start"] - 3.0) <= pred["ts_sec"] <= (exp["ts_end"] + 3.0):
                    matched_pred.add(idx)
                    hit = True
                    break
            if hit:
                tp += 1
            else:
                fn += 1
        fp += len(predicted) - len(matched_pred)

    if evaluated_videos == 0 or (tp + fn) == 0:
        return {
            "status": "o'lchanmagan",
            "reason": "Mos video fayl yoki yorliq topilmadi",
            "precision": "o'lchanmagan",
            "recall": "o'lchanmagan",
            "false_alarms_per_hour": "o'lchanmagan",
        }

    precision = round(tp / float(tp + fp), 4) if (tp + fp) > 0 else 0.0
    recall = round(tp / float(tp + fn), 4) if (tp + fn) > 0 else 0.0
    hours = max(total_duration_sec / 3600.0, 1e-6)
    return {
        "status": "o'lchangan",
        "videos": evaluated_videos,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": precision,
        "recall": recall,
        "false_alarms_per_hour": round(fp / hours, 2),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="KassaNazorat Edge Evaluation")
    parser.add_argument("--eval-dir", default="edge/eval/videos")
    parser.add_argument("--config", default="edge/config.example.yaml")
    args = parser.parse_args()
    print(json.dumps(evaluate_dataset(args.eval_dir, args.config), ensure_ascii=False, indent=2))
