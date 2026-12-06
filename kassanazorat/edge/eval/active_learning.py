"""Active learning loop: dataset export -> retrain -> model registry -> shadow comparison -> canary."""

import json
from pathlib import Path
from typing import Any, Dict, List


def retrain_threshold_model(labeled_samples: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Learns optimal confidence threshold from owner-labeled samples (or marks unmeasured if empty)."""
    if not labeled_samples:
        return {
            "version": "v2.1-candidate",
            "status": "o'lchanmagan",
            "recommended_threshold": 0.55,
            "sample_count": 0,
        }

    confirmed = [s["confidence"] for s in labeled_samples if s.get("verdict") == "tasdiqlandi"]
    false_pos = [s["confidence"] for s in labeled_samples if s.get("verdict") == "notogri_signal"]
    if confirmed and false_pos:
        rec_thresh = round((sum(confirmed) / len(confirmed) + sum(false_pos) / len(false_pos)) / 2.0, 2)
    elif confirmed:
        rec_thresh = round(min(confirmed) * 0.95, 2)
    else:
        rec_thresh = 0.65

    return {
        "version": f"v2.1-n{len(labeled_samples)}",
        "status": "tayyor",
        "recommended_threshold": max(0.4, min(0.9, rec_thresh)),
        "sample_count": len(labeled_samples),
    }


def evaluate_shadow_mode(
    prod_predictions: List[bool],
    shadow_predictions: List[bool],
    ground_truth: List[bool],
) -> Dict[str, Any]:
    """Compare production model vs shadow candidate without affecting live alerts."""
    if not ground_truth or len(prod_predictions) != len(ground_truth) or len(shadow_predictions) != len(ground_truth):
        return {"status": "o'lchanmagan", "promote_to_canary": False}

    prod_acc = sum(1 for p, g in zip(prod_predictions, ground_truth) if p == g) / len(ground_truth)
    shad_acc = sum(1 for s, g in zip(shadow_predictions, ground_truth) if s == g) / len(ground_truth)
    return {
        "status": "o'lchangan",
        "prod_accuracy": round(prod_acc, 4),
        "shadow_accuracy": round(shad_acc, 4),
        "delta": round(shad_acc - prod_acc, 4),
        "promote_to_canary": shad_acc >= prod_acc,
    }
