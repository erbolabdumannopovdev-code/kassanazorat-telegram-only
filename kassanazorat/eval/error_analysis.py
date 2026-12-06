"""Error categorization, Top-5 root cause ranking with fix plans, and feature ablation study."""

from collections import Counter
from typing import Any, Dict, List, Sequence

from edge.explainable_score import compute_explainable_confidence


REMEDIATION_PLANS = {
    "yoruglik": "Avto-ekspozitsiya tekshiruvini yoqish, kassa ustiga LED yoritish qo'shish va gamma/brightness augmentatsiya bilan o'qitish.",
    "tosilish": "Kamera balandligini 2.2-2.6m ga ko'tarish (30-45° burchak) va ByteTracker max_disappeared parametrini oshirish.",
    "burchak": "Kamera avto-kalibrlash (suggest_zones) va tamper ogohlantirishi orqali poligonlarni qayta moslash.",
    "tirbandlik": "Navbat zonasini skaner zonasidan aniq ajratish va debounce/window_sec ni validatsiya to'plamida sozlash.",
    "boshqa": "3-kunlik jim kalibrlash rejimi orqali do'konning o'z chegaralarini moslash.",
}


def analyze_errors(error_records: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Ranks top-5 error causes from FP/FN records with reason tags."""
    if not error_records:
        return {
            "status": "o'lchanmagan",
            "total_errors": 0,
            "top_5_causes": [],
            "note": "Real FP/FN xato namunalari hali yig'ilmagan.",
        }

    counts = Counter(str(r.get("reason_tag") or "boshqa") for r in error_records)
    total = len(error_records)
    top5: List[Dict[str, Any]] = []
    for reason, cnt in counts.most_common(5):
        top5.append(
            {
                "reason_tag": reason,
                "count": cnt,
                "share_pct": round((cnt / float(total)) * 100.0, 1),
                "remediation_plan": REMEDIATION_PLANS.get(reason, REMEDIATION_PLANS["boshqa"]),
            }
        )
    return {"status": "o'lchangan", "total_errors": total, "top_5_causes": top5}


def run_ablation_study(samples: Sequence[Dict[str, Any]], threshold: float = 0.65) -> Dict[str, Any]:
    """Measures precision/recall/F1 when each signal (zone, hand, beep, pos) is toggled."""
    if not samples:
        return {"status": "o'lchanmagan", "reason": "Ablation uchun yorliqlangan namunalar yo'q", "configs": {}}

    configs = {
        "full_4_signals": ("zone", "hand", "beep", "pos"),
        "minus_audio_beep": ("zone", "hand", "pos"),
        "minus_hand_track": ("zone", "beep", "pos"),
        "minus_pos_match": ("zone", "hand", "beep"),
        "zone_only": ("zone",),
    }

    results: Dict[str, Any] = {}
    for name, active in configs.items():
        tp = fp = fn = 0
        for s in samples:
            zone_bypassed = bool(s.get("zone_sequence_ok", False)) if "zone" in active else False
            hand_green = bool(s.get("hand_crossed_scanner", False)) if "hand" in active else False
            beep_det = bool(s.get("beep_detected", False))
            beep_en = "beep" in active
            pos_matched = bool(s.get("pos_receipt_found", False)) if "pos" in active else False
            score = compute_explainable_confidence(
                zone_bypassed=zone_bypassed,
                beep_detected=beep_det,
                beep_enabled=beep_en,
                hand_passed_green=hand_green,
                pos_receipt_matched=pos_matched,
            )["total_confidence"]
            pred = score >= threshold
            gt = bool(s.get("is_bypass", False))
            if pred and gt:
                tp += 1
            elif pred and not gt:
                fp += 1
            elif not pred and gt:
                fn += 1
        prec = round(tp / float(tp + fp), 4) if (tp + fp) > 0 else 0.0
        rec = round(tp / float(tp + fn), 4) if (tp + fn) > 0 else 0.0
        f1 = round((2 * prec * rec) / (prec + rec), 4) if (prec + rec) > 0 else 0.0
        results[name] = {"tp": tp, "fp": fp, "fn": fn, "precision": prec, "recall": rec, "f1": f1}

    return {"status": "o'lchangan", "sample_count": len(samples), "configs": results}
