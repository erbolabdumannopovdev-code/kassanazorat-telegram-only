"""Pure statistical POS-only anomaly detection (no camera required — Lite package)."""

import statistics
from typing import Any, Dict, List


POS_ANOMALY_TYPES = (
    "void",
    "refund",
    "discount_abuse",
    "price_override",
    "no_sale_drawer_open",
    "late_edit",
)


def detect_cashier_pos_anomalies(
    cashier_counts: Dict[str, int],
    metric_label: str = "bekor qilingan chek",
    z_threshold: float = 2.0,
) -> List[Dict[str, Any]]:
    """Robust Z-Score (Median + MAD) over cashier counts with human-readable Uzbek explanation."""
    if len(cashier_counts) < 2:
        return []

    values = list(cashier_counts.values())
    med = statistics.median(values)
    abs_devs = [abs(v - med) for v in values]
    mad = statistics.median(abs_devs)
    mean_val = sum(values) / float(len(values))

    anomalies: List[Dict[str, Any]] = []
    for cashier_id, count in cashier_counts.items():
        if mad > 0:
            z_score = 0.6745 * (count - med) / mad
        else:
            # When MAD == 0 (all others equal), compare ratio to median/mean
            z_score = (count - med) / max(1.0, mean_val * 0.35)

        if z_score >= z_threshold and count > med:
            ratio = round(count / max(0.5, mean_val), 1)
            anomalies.append(
                {
                    "cashier_id": cashier_id,
                    "count": count,
                    "baseline_mean": round(mean_val, 2),
                    "z_score": round(z_score, 2),
                    "ratio": ratio,
                    "explanation": f"Ushbu kassir ({cashier_id}) uchun o'rtachadan {ratio}x ko'p {metric_label} ({count} ta)",
                    "warning": "signal isbot emas",
                }
            )
    return anomalies


def compute_inventory_shrinkage(items: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Compare expected POS stock vs actual counted inventory."""
    discrepancies: List[Dict[str, Any]] = []
    total_shrink_uzs = 0.0
    for it in items:
        expected = float(it["expected_qty"])
        actual = float(it["actual_qty"])
        price = float(it["unit_price_uzs"])
        diff_qty = round(expected - actual, 3)
        if diff_qty > 0:
            loss_uzs = round(diff_qty * price, 2)
            total_shrink_uzs += loss_uzs
            discrepancies.append(
                {
                    "sku": it["sku"],
                    "name": it["name"],
                    "missing_qty": diff_qty,
                    "loss_uzs": loss_uzs,
                }
            )
    return {
        "items_checked": len(items),
        "discrepancy_count": len(discrepancies),
        "total_shrinkage_uzs": round(total_shrink_uzs, 2),
        "discrepancies": discrepancies,
    }
