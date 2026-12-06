from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException

from backend.auth import Role, get_current_user, require_roles
from backend.database import get_conn, init_db, record_audit_log, utc_now_iso
from backend.services.evaluation import compute_pilot_criteria

router = APIRouter(prefix="/api/v2", tags=["Pilot Operations & Churn"])


@router.get("/superadmin/pilots-board")
def superadmin_pilots_board(user: Dict[str, str] = Depends(require_roles(Role.owner, Role.super_admin))) -> Dict[str, Any]:
    init_db()
    with get_conn() as conn:
        pilots = conn.execute("SELECT * FROM pilot_applications ORDER BY id DESC").fetchall()
        total_events = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
        crit = compute_pilot_criteria(conn, user["organization_id"])

    board: List[Dict[str, Any]] = []
    for p in pilots:
        created = datetime.fromisoformat(p["created_at"].replace("Z", "+00:00"))
        day_num = max(1, (datetime.now(timezone.utc) - created).days + 1)
        conf_pct = crit["progress"]["confirmed_pct"]
        ready_to_pay = bool(crit["pilot_passed"])
        board.append(
            {
                "pilot_id": p["id"],
                "store_name": p["store_name"],
                "city": p["city"],
                "status": p["status"],
                "day_number": min(30, day_num),
                "events_count": total_events,
                "confirmation_pct": conf_pct if conf_pct is not None else "o'lchanmagan",
                "issues": [] if total_events > 0 else ["Hali hodisa kelmagan"],
                "next_step": "To'lovga o'tkazish" if ready_to_pay else "Egasi tasdiqlashini yig'ish",
                "ready_for_payment": ready_to_pay,
            }
        )
    return {"items": board}


@router.post("/pilot/dataset/export")
def export_labeled_dataset_with_consent(user: Dict[str, str] = Depends(require_roles(Role.owner, Role.super_admin))) -> Dict[str, Any]:
    """Yorliqlangan dataset eksporti — rozilik (consent_records) bo'lmasa hech narsa eksport qilinmaydi."""
    init_db()
    with get_conn() as conn:
        consent_cnt = conn.execute(
            "SELECT COUNT(*) FROM consent_records WHERE organization_id = ?", (user["organization_id"],)
        ).fetchone()[0]
        if consent_cnt == 0:
            raise HTTPException(
                status_code=403,
                detail="Rozilik topilmadi: kassir/egasi roziligi bo'lmasa dataset saqlanmaydi va eksport qilinmaydi.",
            )
        rows = conn.execute(
            "SELECT event_id, register_id, type, confidence, verdict, ts_end FROM events WHERE verdict IN ('tasdiqlandi', 'notogri_signal')"
        ).fetchall()
        record_audit_log(conn, user["user_id"], user["role"], "export_labeled_dataset", "dataset", user["organization_id"], {"count": len(rows)})
    return {"consent_verified": True, "count": len(rows), "samples": [dict(r) for r in rows]}


@router.get("/pilot/decision")
def pilot_decision_page(user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, Any]:
    init_db()
    with get_conn() as conn:
        crit = compute_pilot_criteria(conn, user["organization_id"])
    return {
        "question": "30 kunlik pilot yakunlandi — pullik tarifga o'tamizmi?",
        "pilot_criteria": crit,
        "recommended_action": "Pullik tarifga o'tish" if crit["pilot_passed"] else "Zonalarni sozlab qo'shimcha kuzatish",
    }


@router.post("/pilot/convert-to-paid")
def convert_pilot_to_paid(
    plan_code: str = "pro",
    registers_count: int = 3,
    user: Dict[str, str] = Depends(require_roles(Role.owner)),
) -> Dict[str, Any]:
    from backend.services.billing import calculate_subscription_amount

    calc = calculate_subscription_amount(plan_code, "monthly", registers_count)
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO subscriptions (organization_id, plan_code, billing_cycle, registers_count, amount_uzs, provider, status, label, created_at)
            VALUES (?, ?, 'monthly', ?, ?, 'sandbox', 'sandbox_pending', 'PILOT_CONVERTED', ?)
            """,
            (user["organization_id"], plan_code, registers_count, calc["amount_uzs"], utc_now_iso()),
        )
        record_audit_log(conn, user["user_id"], user["role"], "pilot_convert_to_paid", "subscription", str(cur.lastrowid), calc)
    return {"subscription_id": cur.lastrowid, "plan_code": plan_code, "amount_uzs": calc["amount_uzs"], "mode": "sandbox"}


@router.get("/superadmin/churn-risks")
def list_churn_risks(user: Dict[str, str] = Depends(require_roles(Role.owner, Role.super_admin))) -> Dict[str, Any]:
    init_db()
    cutoff = (datetime.now(timezone.utc) - timedelta(days=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
    with get_conn() as conn:
        stores = conn.execute("SELECT id, name, city FROM stores").fetchall()
        risks: List[Dict[str, Any]] = []
        for s in stores:
            recent_cnt = conn.execute(
                "SELECT COUNT(*) FROM events WHERE store_id = ? AND created_at >= ?", (s["id"], cutoff)
            ).fetchone()[0]
            if recent_cnt == 0:
                risks.append(
                    {
                        "store_id": s["id"],
                        "store_name": s["name"],
                        "city": s["city"],
                        "recent_events_3d": 0,
                        "reminder_uz": f"Salom! {s['name']} do'konida oxirgi 3 kunda KassaNazorat signallari ko'rinmadi — kamera va internetni tekshirib qo'yaylikmi?",
                        "reminder_ru": f"Здравствуйте! В магазине {s['name']} за последние 3 дня не поступали сигналы KassaNazorat — давайте проверим камеру и интернет?",
                    }
                )
    return {"at_risk_count": len(risks), "items": risks}
