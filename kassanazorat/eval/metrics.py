"""Evaluation metrics with 95% Wilson confidence intervals, per-type breakdown, and inter-annotator agreement."""

import math
from typing import Any, Dict, List, Optional, Sequence, Tuple


def wilson_ci(successes: int, total: int, z: float = 1.96) -> Tuple[float, float]:
    if total <= 0:
        return (0.0, 0.0)
    p = successes / float(total)
    denom = 1.0 + (z * z) / total
    center = (p + (z * z) / (2.0 * total)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * total)) / total)) / denom
    return (round(max(0.0, center - half), 4), round(min(1.0, center + half), 4))


def compute_detection_metrics(
    gt_events: Sequence[Dict[str, Any]],
    pred_events: Sequence[Dict[str, Any]],
    total_register_hours: float,
    tolerance_sec: float = 3.0,
    min_samples: int = 5,
) -> Dict[str, Any]:
    """Computes overall & per-type precision, recall, F1, latency, FA/hour with 95% CI."""
    if not gt_events:
        return {"status": "o'lchanmagan", "reason": "Ground truth hodisalar yo'q"}

    types = sorted({str(e["type"]) for e in gt_events} | {str(e["type"]) for e in pred_events})
    per_type: Dict[str, Any] = {}
    total_tp = total_fp = total_fn = 0
    all_latencies: List[float] = []

    for ev_type in types:
        gts = [e for e in gt_events if e.get("type") == ev_type]
        preds = [p for p in pred_events if p.get("type") == ev_type]
        matched_p = set()
        tp = fn = 0
        latencies: List[float] = []

        for g in gts:
            hit = False
            g_start = float(g.get("ts_start", 0.0))
            g_end = float(g.get("ts_end", g_start))
            for idx, p in enumerate(preds):
                if idx in matched_p:
                    continue
                p_ts = float(p.get("ts_sec", 0.0))
                if (g_start - tolerance_sec) <= p_ts <= (g_end + tolerance_sec):
                    matched_p.add(idx)
                    hit = True
                    lat = max(0.0, p_ts - g_start)
                    latencies.append(lat)
                    all_latencies.append(lat)
                    break
            if hit:
                tp += 1
            else:
                fn += 1

        fp = len(preds) - len(matched_p)
        total_tp += tp
        total_fp += fp
        total_fn += fn

        if (tp + fn) < min_samples:
            per_type[ev_type] = {
                "status": "yetarli emas",
                "support": tp + fn,
                "min_required": min_samples,
                "precision": "yetarli emas",
                "recall": "yetarli emas",
                "f1": "yetarli emas",
            }
        else:
            prec = round(tp / float(tp + fp), 4) if (tp + fp) > 0 else 0.0
            rec = round(tp / float(tp + fn), 4) if (tp + fn) > 0 else 0.0
            f1 = round((2 * prec * rec) / (prec + rec), 4) if (prec + rec) > 0 else 0.0
            hours = max(total_register_hours, 1e-6)
            per_type[ev_type] = {
                "status": "o'lchangan",
                "tp": tp,
                "fp": fp,
                "fn": fn,
                "precision": prec,
                "precision_ci95": list(wilson_ci(tp, tp + fp)),
                "recall": rec,
                "recall_ci95": list(wilson_ci(tp, tp + fn)),
                "f1": f1,
                "false_alarms_per_register_hour": round(fp / hours, 2),
                "avg_latency_sec": round(sum(latencies) / len(latencies), 3) if latencies else "o'lchanmagan",
            }

    if (total_tp + total_fn) < min_samples:
        return {
            "status": "yetarli emas",
            "support": total_tp + total_fn,
            "min_required": min_samples,
            "per_type": per_type,
        }

    prec = round(total_tp / float(total_tp + total_fp), 4) if (total_tp + total_fp) > 0 else 0.0
    rec = round(total_tp / float(total_tp + total_fn), 4) if (total_tp + total_fn) > 0 else 0.0
    f1 = round((2 * prec * rec) / (prec + rec), 4) if (prec + rec) > 0 else 0.0
    hours = max(total_register_hours, 1e-6)
    return {
        "status": "o'lchangan",
        "tp": total_tp,
        "fp": total_fp,
        "fn": total_fn,
        "precision": prec,
        "precision_ci95": list(wilson_ci(total_tp, total_tp + total_fp)),
        "recall": rec,
        "recall_ci95": list(wilson_ci(total_tp, total_tp + total_fn)),
        "f1": f1,
        "false_alarms_per_register_hour": round(total_fp / hours, 2),
        "avg_latency_sec": round(sum(all_latencies) / len(all_latencies), 3) if all_latencies else "o'lchanmagan",
        "per_type": per_type,
    }


def inter_annotator_agreement(
    annotator_a: Sequence[Dict[str, Any]],
    annotator_b: Sequence[Dict[str, Any]],
    tolerance_sec: float = 3.0,
) -> Dict[str, Any]:
    """Computes agreement percentage between two annotators marking events on the same timeline."""
    if not annotator_a and not annotator_b:
        return {"status": "o'lchanmagan", "agreement_pct": "o'lchanmagan"}
    if not annotator_a or not annotator_b:
        return {"status": "o'lchangan", "matched": 0, "total_unique": len(annotator_a) + len(annotator_b), "agreement_pct": 0.0}

    matched_b = set()
    matches = 0
    for a in annotator_a:
        a_start = float(a.get("ts_start", 0.0))
        a_end = float(a.get("ts_end", a_start))
        for j, b in enumerate(annotator_b):
            if j in matched_b:
                continue
            b_start = float(b.get("ts_start", 0.0))
            b_end = float(b.get("ts_end", b_start))
            if a.get("type") == b.get("type") and abs(a_start - b_start) <= tolerance_sec and abs(a_end - b_end) <= tolerance_sec:
                matched_b.add(j)
                matches += 1
                break

    total_unique = len(annotator_a) + len(annotator_b) - matches
    pct = round((matches / float(total_unique)) * 100.0, 2) if total_unique > 0 else 0.0
    return {
        "status": "o'lchangan",
        "annotator_a_count": len(annotator_a),
        "annotator_b_count": len(annotator_b),
        "matched": matches,
        "total_unique": total_unique,
        "agreement_pct": pct,
    }
