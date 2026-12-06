import io
import sqlite3
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from backend.auth import Role, get_current_user, require_roles
from backend.database import get_conn, init_db, record_audit_log, utc_now_iso
from backend.services.evaluation import compute_pilot_criteria

router = APIRouter(prefix="/api/v2", tags=["BI, Admin & Growth"])


class FootfallIn(BaseModel):
    store_id: str = Field(default="store-chilonzor-01")
    entered_count: int = Field(..., ge=0)
    exited_count: int = Field(..., ge=0)


class NLQueryIn(BaseModel):
    question: str = Field(..., min_length=3, max_length=300)


class PharmacyRuleIn(BaseModel):
    store_id: str = Field(default="store-chilonzor-01")
    drug_name: str = Field(..., min_length=2, max_length=120)
    requires_prescription: bool = True
    controlled_substance: bool = False


class PharmacyReceiptCheckIn(BaseModel):
    store_id: str = Field(default="store-chilonzor-01")
    items: List[str]


@router.get("/bi/queue-forecast")
def queue_forecast(user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, Any]:
    init_db()
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT substr(ts_end, 12, 2) AS hr, COUNT(*) AS cnt FROM events WHERE type = 'queue_long' GROUP BY hr ORDER BY cnt DESC LIMIT 3"
        ).fetchall()
    if not rows:
        return {
            "status": "yetarli_malumot_yoq",
            "recommendation": "Navbat tarixi yig'ilmoqda; hozircha qo'shimcha kassa tavsiyasi yo'q.",
            "peak_hours": [],
        }
    top_hr = rows[0]["hr"] or "18"
    next_hr = f"{(int(top_hr) + 1) % 24:02d}"
    return {
        "status": "ok",
        "recommendation": f"Bugun {top_hr}:00–{next_hr}:00 oralig'ida 2-kassani ochish tavsiya etiladi.",
        "peak_hours": [{"hour": f"{r['hr']}:00", "queue_events": r["cnt"]} for r in rows],
    }


@router.post("/bi/footfall")
def record_footfall(body: FootfallIn, user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, Any]:
    init_db()
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO footfall_logs (store_id, ts, entered_count, exited_count) VALUES (?, ?, ?, ?)",
            (body.store_id, utc_now_iso(), body.entered_count, body.exited_count),
        )
    return {"status": "saqlandi"}


@router.get("/bi/conversion")
def get_conversion(user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, Any]:
    init_db()
    with get_conn() as conn:
        entered = conn.execute("SELECT COALESCE(SUM(entered_count), 0) FROM footfall_logs").fetchone()[0]
        receipts = conn.execute("SELECT COUNT(*) FROM pos_receipts").fetchone()[0]
    if entered == 0:
        return {"conversion_pct": "o'lchanmagan", "entered": 0, "receipts": receipts}
    return {
        "conversion_pct": round((receipts / float(entered)) * 100.0, 2),
        "entered": entered,
        "receipts": receipts,
    }


@router.get("/bi/weekly-summary")
def get_weekly_summary(user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, Any]:
    init_db()
    with get_conn() as conn:
        total = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
        bypass = conn.execute("SELECT COUNT(*) FROM events WHERE type = 'bypass_scan'").fetchone()[0]
        queue = conn.execute("SELECT COUNT(*) FROM events WHERE type = 'queue_long'").fetchone()[0]
        confirmed = conn.execute("SELECT COUNT(*) FROM events WHERE verdict = 'tasdiqlandi'").fetchone()[0]
        top_reg = conn.execute("SELECT register_id, COUNT(*) AS cnt FROM events GROUP BY register_id ORDER BY cnt DESC LIMIT 1").fetchone()
    top_name = top_reg["register_id"] if top_reg else "yo'q"
    lines = [
        f"1. Jami qayd etilgan hodisalar: {total} ta (faqat haqiqiy baza ma'lumoti).",
        f"2. Skanerni chetlab o'tish (bypass_scan): {bypass} ta; 5+ navbat: {queue} ta.",
        f"3. Egasi tomonidan tasdiqlangan hodisalar: {confirmed} ta.",
        f"4. Eng ko'p signal tushgan kassa: {top_name}.",
        "5. Tavsiya: tasdiqlanmagan signallarni ko'rib chiqing — signal isbot emas.",
    ]
    return {"summary_lines": lines}


@router.post("/bi/nl-query")
def nl_to_sql_sandbox(body: NLQueryIn, user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, Any]:
    """Safe read-only NL-to-SQL mapper (no arbitrary SQL execution from user input)."""
    q = body.question.lower()
    if "navbat" in q:
        sql = "SELECT register_id AS label, COUNT(*) AS value FROM events WHERE type = 'queue_long' GROUP BY register_id ORDER BY value DESC"
        answer_prefix = "Navbat signallari kassalar bo'yicha:"
    elif "tasdiq" in q:
        sql = "SELECT COALESCE(verdict, 'tekshirilmagan') AS label, COUNT(*) AS value FROM events GROUP BY verdict"
        answer_prefix = "Tasdiqlash holati:"
    else:
        sql = "SELECT register_id AS label, COUNT(*) AS value FROM events GROUP BY register_id ORDER BY value DESC"
        answer_prefix = "Kassalar bo'yicha hodisalar soni:"

    if not sql.strip().upper().startswith("SELECT"):
        raise HTTPException(status_code=403, detail="Faqat o'qish (SELECT) ruxsat etilgan")

    with get_conn() as conn:
        rows = conn.execute(sql).fetchall()
    chart_data = [{"label": r["label"], "value": r["value"]} for r in rows]
    return {"question": body.question, "sql_readonly": sql, "answer": answer_prefix, "chart_data": chart_data}


@router.get("/bi/benchmark")
def anonymous_benchmark(min_stores: int = Query(default=5, ge=2), user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, Any]:
    with get_conn() as conn:
        store_cnt = conn.execute("SELECT COUNT(*) FROM stores").fetchone()[0]
    if store_cnt < min_stores:
        return {
            "available": False,
            "reason": f"Anonim benchmark uchun kamida {min_stores} ta do'kon kerak (hozir: {store_cnt})",
        }
    return {"available": True, "stores_count": store_cnt}


@router.post("/pharmacy/rules")
def add_pharmacy_rule(
    body: PharmacyRuleIn,
    user: Dict[str, str] = Depends(require_roles(Role.owner, Role.manager)),
) -> Dict[str, Any]:
    init_db()
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO pharmacy_rules (store_id, drug_name, requires_prescription, controlled_substance) VALUES (?, ?, ?, ?)",
            (body.store_id, body.drug_name, 1 if body.requires_prescription else 0, 1 if body.controlled_substance else 0),
        )
    return {"id": cur.lastrowid, "drug_name": body.drug_name}


@router.post("/pharmacy/check-receipt")
def check_pharmacy_receipt(body: PharmacyReceiptCheckIn, user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, Any]:
    init_db()
    with get_conn() as conn:
        rules = conn.execute("SELECT * FROM pharmacy_rules WHERE store_id = ?", (body.store_id,)).fetchall()
    flagged: List[Dict[str, Any]] = []
    for item in body.items:
        for r in rules:
            if r["drug_name"].lower() in item.lower():
                flagged.append(
                    {
                        "item": item,
                        "requires_prescription": bool(r["requires_prescription"]),
                        "controlled_substance": bool(r["controlled_substance"]),
                        "notice": "Retsept va nazoratdagi dori tekshiruvi talab etiladi",
                    }
                )
    return {"mode": "dorixona", "flagged_items": flagged}


@router.get("/superadmin/overview")
def superadmin_overview(user: Dict[str, str] = Depends(require_roles(Role.owner))) -> Dict[str, Any]:
    init_db()
    with get_conn() as conn:
        mrr = conn.execute("SELECT COALESCE(SUM(amount_uzs), 0) FROM subscriptions WHERE COALESCE(label, '') != 'INTERNAL_TEST'").fetchone()[0]
        orgs = conn.execute("SELECT COUNT(*) FROM organizations").fetchone()[0]
        devs = conn.execute("SELECT COUNT(*) FROM devices WHERE active = 1").fetchone()[0]
        tickets_open = conn.execute("SELECT COUNT(*) FROM support_tickets WHERE status = 'ochiq'").fetchone()[0]
        funnel_rows = conn.execute("SELECT status, COUNT(*) AS cnt FROM pilot_applications GROUP BY status").fetchall()
    est_cloud_cost = orgs * 85000.0
    return {
        "mrr_uzs": float(mrr),
        "active_organizations": orgs,
        "active_devices": devs,
        "open_tickets": tickets_open,
        "estimated_cloud_cost_uzs": est_cloud_cost,
        "gross_margin_uzs": float(mrr) - est_cloud_cost,
        "pilot_funnel": {r["status"]: r["cnt"] for r in funnel_rows},
    }


@router.get("/reports/pilot-result.pdf")
def generate_pilot_result_pdf(user: Dict[str, str] = Depends(require_roles(Role.owner, Role.manager))):
    init_db()
    with get_conn() as conn:
        crit = compute_pilot_criteria(conn, user["organization_id"])
        total = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setFont("Helvetica-Bold", 16)
    c.drawString(40, 800, "KassaNazorat — 30 Kunlik Pilot Natija Hisoboti")
    c.setFont("Helvetica", 11)
    c.drawString(40, 770, f"Holat: {crit['status']} | Pilot o'tdimi: {crit['pilot_passed']}")
    c.drawString(40, 750, f"Jami hodisalar: {total} | Tekshirilgan: {crit['progress']['reviewed_count']}")
    c.drawString(40, 730, "Tavsiya: Haqiqiy ma'lumotlar asosida qaror qabul qiling (signal isbot emas).")
    c.save()
    return Response(
        content=buf.getvalue(),
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="pilot_natija_hisoboti.pdf"'},
    )


@router.get("/growth/pricing-experiment")
def pricing_ab_variant(visitor_id: str = Query(default="anon")) -> Dict[str, Any]:
    variant = "B" if sum(ord(ch) for ch in visitor_id) % 2 == 1 else "A"
    return {
        "variant": variant,
        "cookie_free": True,
        "highlight_plan": "pro" if variant == "A" else "chain",
    }


@router.post("/billing/sandbox/{provider}/webhook")
def billing_sandbox_webhook(provider: str, subscription_id: int, event: str = "payment_succeeded") -> Dict[str, Any]:
    if provider not in ("payme", "click", "uzum"):
        raise HTTPException(status_code=400, detail="Provider payme, click yoki uzum bo'lishi kerak")
    new_status = "active_sandbox" if event == "payment_succeeded" else "payment_failed_sandbox"
    with get_conn() as conn:
        cur = conn.execute("UPDATE subscriptions SET status = ? WHERE id = ?", (new_status, subscription_id))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Obuna topilmadi")
    return {"mode": "sandbox", "provider": provider, "subscription_id": subscription_id, "status": new_status}
