import io
from typing import Any, Dict, List

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


def generate_summary_pdf(period_label: str, accuracy: Dict[str, Any], events: List[Dict[str, Any]]) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    y = 800
    c.setFont("Helvetica-Bold", 16)
    c.drawString(40, y, f"KassaNazorat — {period_label} Hisobot")
    y -= 28
    c.setFont("Helvetica", 11)
    c.drawString(40, y, f"Aniqlik holati: {accuracy.get('status')} | Tekshirilgan: {accuracy.get('reviewed_count')}")
    y -= 18
    c.drawString(40, y, f"Jami hodisalar (so'nggi): {len(events)}")
    y -= 28
    c.setFont("Helvetica-Bold", 11)
    c.drawString(40, y, "Vaqt | Kassa | Turi | Holat")
    y -= 16
    c.setFont("Helvetica", 9)
    for ev in events[:25]:
        if y < 50:
            c.showPage()
            y = 800
        line = f"{ev['ts_end']} | {ev['register_id']} | {ev['type']} | {ev.get('review_status', 'yangi')}"
        c.drawString(40, y, line[:95])
        y -= 14
    c.save()
    return buf.getvalue()


def generate_shift_pdf(ratings: List[Dict[str, Any]]) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    y = 800
    c.setFont("Helvetica-Bold", 16)
    c.drawString(40, y, "KassaNazorat — Smena Hisoboti")
    y -= 30
    c.setFont("Helvetica", 11)
    for r in ratings:
        c.drawString(
            40,
            y,
            f"{r['register_id']}: Ball={r['score']}/100 ({r['grade']}) | Bypass={r['bypass_scan_count']} | Navbat={r['queue_long_count']} | POS={r['pos_mismatch_count']}",
        )
        y -= 20
    c.save()
    return buf.getvalue()


def generate_invoice_pdf(
    org_name: str,
    plan_code: str,
    billing_cycle: str,
    registers_count: int,
    amount_uzs: float,
    invoice_no: str,
) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    y = 800
    c.setFont("Helvetica-Bold", 16)
    c.drawString(40, y, f"HISOB-FAKTURA #{invoice_no}")
    y -= 30
    c.setFont("Helvetica", 11)
    c.drawString(40, y, f"Tashkilot: {org_name}")
    y -= 20
    c.drawString(40, y, f"Tarif: {plan_code.upper()} ({billing_cycle})")
    y -= 20
    c.drawString(40, y, f"Kassalar soni: {registers_count}")
    y -= 20
    c.drawString(40, y, f"To'lov summasi: {int(amount_uzs):,} UZS")
    y -= 24
    c.setFont("Helvetica-Oblique", 10)
    c.drawString(40, y, "Izoh: Sandbox rejimida yaratilgan namuna hisob-faktura.")
    c.save()
    return buf.getvalue()
