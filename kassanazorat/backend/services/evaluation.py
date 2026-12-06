import json
import sqlite3
from collections import defaultdict
from typing import Any, Dict, List


def compute_accuracy_metrics(conn: sqlite3.Connection, org_id: str = "org-demo-01") -> Dict[str, Any]:
    row_cfg = conn.execute(
        "SELECT min_eval_samples FROM settings WHERE organization_id = ?", (org_id,)
    ).fetchone()
    min_samples = int(row_cfg["min_eval_samples"]) if row_cfg else 20

    rows = conn.execute(
        """
        SELECT verdict FROM events
        WHERE verdict IN ('tasdiqlandi', 'notogri_signal')
        """
    ).fetchall()
    total_reviewed = len(rows)
    confirmed = sum(1 for r in rows if r["verdict"] == "tasdiqlandi")
    false_pos = sum(1 for r in rows if r["verdict"] == "notogri_signal")

    if total_reviewed < min_samples or total_reviewed == 0:
        return {
            "status": "o'lchanmagan",
            "reason": f"Kamida {min_samples} ta tasdiqlangan/tekshirilgan hodisa kerak (hozir: {total_reviewed})",
            "reviewed_count": total_reviewed,
            "min_eval_samples": min_samples,
            "confirmed_count": confirmed,
            "false_positive_count": false_pos,
            "precision": None,
            "false_positive_rate": None,
            "confirmation_rate_pct": None,
        }

    precision = round(confirmed / total_reviewed, 4)
    fpr = round(false_pos / total_reviewed, 4)
    return {
        "status": "o'lchangan",
        "reviewed_count": total_reviewed,
        "min_eval_samples": min_samples,
        "confirmed_count": confirmed,
        "false_positive_count": false_pos,
        "precision": precision,
        "false_positive_rate": fpr,
        "confirmation_rate_pct": round(precision * 100, 2),
    }


def compute_pilot_criteria(conn: sqlite3.Connection, org_id: str = "org-demo-01") -> Dict[str, Any]:
    metrics = compute_accuracy_metrics(conn, org_id)
    if metrics["status"] == "o'lchanmagan":
        return {
            "pilot_passed": False,
            "status": "o'lchanmagan",
            "criteria": {"min_confirmed_pct": 70.0, "max_false_positive_pct": 20.0},
            "progress": {
                "reviewed_count": metrics["reviewed_count"],
                "min_eval_samples": metrics["min_eval_samples"],
                "confirmed_pct": None,
                "false_positive_pct": None,
            },
        }
    conf_pct = metrics["confirmation_rate_pct"]
    fp_pct = round(metrics["false_positive_rate"] * 100, 2)
    passed = conf_pct >= 70.0 and fp_pct < 20.0
    return {
        "pilot_passed": passed,
        "status": "muvaffaqiyatli" if passed else "talabga_javob_bermadi",
        "criteria": {"min_confirmed_pct": 70.0, "max_false_positive_pct": 20.0},
        "progress": {
            "reviewed_count": metrics["reviewed_count"],
            "min_eval_samples": metrics["min_eval_samples"],
            "confirmed_pct": conf_pct,
            "false_positive_pct": fp_pct,
        },
    }


def compute_tuning_recommendations(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT register_id, zone_path_json, ts_end, verdict
        FROM events
        WHERE verdict = 'notogri_signal'
        """
    ).fetchall()
    by_register: Dict[str, int] = defaultdict(int)
    by_hour: Dict[str, int] = defaultdict(int)
    by_zone: Dict[str, int] = defaultdict(int)

    for r in rows:
        by_register[r["register_id"]] += 1
        hour = r["ts_end"][11:13] if len(r["ts_end"]) >= 13 else "00"
        by_hour[hour] += 1
        for z in json.loads(r["zone_path_json"] or "[]"):
            by_zone[z] += 1

    recs: List[Dict[str, Any]] = []
    for reg, cnt in by_register.items():
        if cnt >= 2:
            recs.append(
                {
                    "scope": "kassa",
                    "target": reg,
                    "false_positive_count": cnt,
                    "recommendation": f"{reg} da {cnt} ta noto'g'ri signal: yashil/qizil zona chegarasini va motion_pixel_threshold qiymatini oshiring.",
                }
            )
    for hr, cnt in by_hour.items():
        if cnt >= 2:
            recs.append(
                {
                    "scope": "soat",
                    "target": f"{hr}:00-{hr}:59",
                    "false_positive_count": cnt,
                    "recommendation": f"{hr}:00 soat oralig'ida yorug'lik/soya o'zgarishi sababli MOG2 varThreshold ni tekshiring.",
                }
            )
    for zn, cnt in by_zone.items():
        if cnt >= 2:
            recs.append(
                {
                    "scope": "zona",
                    "target": zn,
                    "false_positive_count": cnt,
                    "recommendation": f"'{zn}' zonasida noto'g'ri signallar ko'p; kamera burchagini va ROI poligonini toraytiring.",
                }
            )
    return recs


def compute_cashier_stats(conn: sqlite3.Connection) -> Dict[str, Any]:
    rows = conn.execute(
        """
        SELECT c.id, c.full_name, c.code,
               COUNT(e.event_id) AS total_signals,
               SUM(CASE WHEN e.verdict = 'tasdiqlandi' THEN 1 ELSE 0 END) AS confirmed_count,
               SUM(CASE WHEN e.verdict = 'notogri_signal' THEN 1 ELSE 0 END) AS false_positive_count
        FROM cashiers c
        LEFT JOIN events e ON e.cashier_id = c.id
        GROUP BY c.id, c.full_name, c.code
        ORDER BY c.code ASC
        """
    ).fetchall()
    return {
        "warning": "signal isbot emas",
        "context_note": "Statistika faqat ko'rib chiqish konteksti uchun beriladi; yakuniy xulosa uchun video dalil va POS chekni solishtiring.",
        "cashiers": [
            {
                "cashier_id": r["id"],
                "full_name": r["full_name"],
                "code": r["code"],
                "total_signals": r["total_signals"] or 0,
                "confirmed_count": r["confirmed_count"] or 0,
                "false_positive_count": r["false_positive_count"] or 0,
            }
            for r in rows
        ],
    }
