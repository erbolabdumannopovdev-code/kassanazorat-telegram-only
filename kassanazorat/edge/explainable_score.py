"""Multi-signal explainable confidence scorer for checkout events."""

from typing import Any, Dict, List


def compute_explainable_confidence(
    zone_bypassed: bool,
    beep_detected: bool,
    beep_enabled: bool = True,
    hand_passed_green: bool = False,
    pos_receipt_matched: bool = False,
) -> Dict[str, Any]:
    factors: List[Dict[str, Any]] = []
    score = 0.0

    if zone_bypassed:
        score += 0.45
        factors.append({"signal": "zona_ketma_ketligi", "detail": "Yashil zonani chetlab qizil zonaga tushdi", "delta": 0.45})
    else:
        score += 0.10
        factors.append({"signal": "zona_ketma_ketligi", "detail": "Yashil -> qizil o'tish", "delta": 0.10})

    if beep_enabled:
        if not beep_detected:
            score += 0.25
            factors.append({"signal": "skaner_ovozi_beep", "detail": "Skaner 'pip' ovozi aniqlanmadi", "delta": 0.25})
        else:
            score -= 0.20
            factors.append({"signal": "skaner_ovozi_beep", "detail": "Skaner ovozi eshitildi", "delta": -0.20})

    if not hand_passed_green:
        score += 0.20
        factors.append({"signal": "qol_trayektoriyasi", "detail": "Qo'l skaner zonasidan o'tmadi", "delta": 0.20})
    else:
        score -= 0.05
        factors.append({"signal": "qol_trayektoriyasi", "detail": "Qo'l skaner zonasida ko'rindi", "delta": -0.05})

    if not pos_receipt_matched:
        score += 0.10
        factors.append({"signal": "pos_chek", "detail": "Vaqt oynasida POS skan topilmadi", "delta": 0.10})

    bounded = round(max(0.05, min(0.99, score)), 2)
    return {"total_confidence": bounded, "factors": factors}
