import hashlib
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from backend.auth import Role, get_current_user, require_roles
from backend.database import get_conn, init_db, record_audit_log, utc_now_iso
from backend.schemas import _pat
from backend.services.billing import calculate_subscription_amount

router = APIRouter(prefix="/api/v2/billing/promo", tags=["Billing & Promo"])

# Rate limit / brute-force lockout state: key -> [failure_timestamps]
_failed_attempts: Dict[str, List[float]] = defaultdict(list)
_locked_until: Dict[str, float] = {}
MAX_FAILED_ATTEMPTS = 5
LOCKOUT_SECONDS = 300


def hash_promo_code(code: str) -> str:
    normalized = code.strip().lower()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _check_rate_and_lockout(key: str) -> None:
    now = time.time()
    if _locked_until.get(key, 0.0) > now:
        raise HTTPException(
            status_code=429,
            detail="Juda ko'p noto'g'ri promo-kod urinishlari. Keyinroq qayta urinib ko'ring.",
        )


def _record_failure(key: str) -> None:
    now = time.time()
    recent = [t for t in _failed_attempts[key] if now - t < 120.0]
    recent.append(now)
    _failed_attempts[key] = recent
    if len(recent) >= MAX_FAILED_ATTEMPTS:
        _locked_until[key] = now + LOCKOUT_SECONDS


class PromoCreateIn(BaseModel):
    code: str = Field(..., min_length=4, max_length=64)
    plan: str = Field(..., **_pat("^(lite|starter|pro|chain)$"))
    discount_percent: float = Field(..., ge=1.0, le=100.0)
    max_redemptions: int = Field(default=1, ge=1, le=10000)
    expires_days: int = Field(default=90, ge=1, le=3650)
    allowed_emails: List[str] = Field(default_factory=list)
    label: str = Field(default="", max_length=40)


class PromoCodeIn(BaseModel):
    code: str = Field(..., min_length=2, max_length=64)
    registers_count: int = Field(default=3, ge=1, le=500)


def _validate_promo_row(conn: Any, code: str, user_email: str, rate_key: str):
    _check_rate_and_lockout(rate_key)
    c_hash = hash_promo_code(code)
    row = conn.execute("SELECT * FROM promo_codes WHERE code_hash = ?", (c_hash,)).fetchone()
    if not row or not row["active"]:
        _record_failure(rate_key)
        raise HTTPException(status_code=404, detail="Promo-kod topilmadi yoki faol emas")

    exp_dt = datetime.fromisoformat(row["expires_at"].replace("Z", "+00:00"))
    if exp_dt < datetime.now(timezone.utc):
        _record_failure(rate_key)
        raise HTTPException(status_code=400, detail="Promo-kod muddati tugagan")

    if row["redemptions_count"] >= row["max_redemptions"]:
        _record_failure(rate_key)
        raise HTTPException(status_code=409, detail="Promo-koddan foydalanish limiti tugagan")

    allowed = [e.strip().lower() for e in (row["allowed_emails"] or "").split(",") if e.strip()]
    if allowed and user_email.strip().lower() not in allowed:
        _record_failure(rate_key)
        raise HTTPException(status_code=403, detail="Ushbu promo-kod sizning email manzilingiz uchun ruxsat etilmagan")

    return row, c_hash


@router.post("/create")
def create_promo_code(
    body: PromoCreateIn,
    user: Dict[str, str] = Depends(require_roles(Role.owner)),
) -> Dict[str, Any]:
    """Faqat super-admin (owner) yangi promo-kod yaratadi; kod faqat hash ko'rinishida saqlanadi."""
    init_db()
    c_hash = hash_promo_code(body.code)
    now = datetime.now(timezone.utc)
    expires_at = (now + timedelta(days=body.expires_days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    allowed_csv = ",".join(e.strip().lower() for e in body.allowed_emails if e.strip())
    with get_conn() as conn:
        existing = conn.execute("SELECT id FROM promo_codes WHERE code_hash = ?", (c_hash,)).fetchone()
        if existing:
            raise HTTPException(status_code=409, detail="Bunday promo-kod allaqachon mavjud")
        cur = conn.execute(
            """
            INSERT INTO promo_codes (
                code_hash, plan, discount_percent, max_redemptions, redemptions_count,
                expires_at, allowed_emails, label, created_by, active, created_at
            ) VALUES (?, ?, ?, ?, 0, ?, ?, ?, ?, 1, ?)
            """,
            (
                c_hash,
                body.plan,
                body.discount_percent,
                body.max_redemptions,
                expires_at,
                allowed_csv,
                body.label,
                user["user_id"],
                utc_now_iso(),
            ),
        )
        record_audit_log(
            conn,
            user["user_id"],
            user["role"],
            "create_promo_code",
            "promo_code",
            c_hash[:12],
            {"plan": body.plan, "discount_percent": body.discount_percent, "label": body.label},
        )
    return {
        "id": cur.lastrowid,
        "code_hash_prefix": c_hash[:12],
        "plan": body.plan,
        "discount_percent": body.discount_percent,
        "expires_at": expires_at,
        "label": body.label,
    }


@router.post("/validate")
def validate_promo(
    body: PromoCodeIn,
    request: Request,
    user: Dict[str, str] = Depends(get_current_user),
) -> Dict[str, Any]:
    init_db()
    rate_key = f"{user['user_id']}:{request.client.host if request.client else 'unknown'}"
    with get_conn() as conn:
        row, c_hash = _validate_promo_row(conn, body.code, user["email"], rate_key)
    calc = calculate_subscription_amount(row["plan"], "monthly", body.registers_count)
    final_uzs = round(calc["amount_uzs"] * (1.0 - row["discount_percent"] / 100.0), 2)
    return {
        "valid": True,
        "plan": row["plan"],
        "discount_percent": row["discount_percent"],
        "label": row["label"],
        "final_amount_uzs": final_uzs,
        "payment_skipped": row["discount_percent"] >= 100.0,
    }


@router.post("/apply")
def apply_promo(
    body: PromoCodeIn,
    request: Request,
    user: Dict[str, str] = Depends(get_current_user),
) -> Dict[str, Any]:
    init_db()
    rate_key = f"{user['user_id']}:{request.client.host if request.client else 'unknown'}"
    now_iso = utc_now_iso()
    with get_conn() as conn:
        row, c_hash = _validate_promo_row(conn, body.code, user["email"], rate_key)
        calc = calculate_subscription_amount(row["plan"], "monthly", body.registers_count)
        final_uzs = round(calc["amount_uzs"] * (1.0 - row["discount_percent"] / 100.0), 2)
        payment_skipped = row["discount_percent"] >= 100.0
        sub_status = "active" if payment_skipped else "sandbox_pending"
        provider = "promo_100" if payment_skipped else "sandbox"

        cur_upd = conn.execute(
            """
            UPDATE promo_codes
            SET redemptions_count = redemptions_count + 1
            WHERE id = ? AND redemptions_count < max_redemptions
            """,
            (row["id"],),
        )
        if cur_upd.rowcount == 0:
            raise HTTPException(status_code=409, detail="Promo-koddan foydalanish limiti tugagan")

        cur_sub = conn.execute(
            """
            INSERT INTO subscriptions (
                organization_id, plan_code, billing_cycle, registers_count,
                amount_uzs, provider, status, label, created_at
            ) VALUES (?, ?, 'monthly', ?, ?, ?, ?, ?, ?)
            """,
            (
                user["organization_id"],
                row["plan"],
                body.registers_count,
                final_uzs,
                provider,
                sub_status,
                row["label"],
                now_iso,
            ),
        )
        record_audit_log(
            conn,
            user["user_id"],
            user["role"],
            "apply_promo_code",
            "promo_code",
            c_hash[:12],
            {
                "promo_id": row["id"],
                "plan": row["plan"],
                "discount_percent": row["discount_percent"],
                "label": row["label"],
                "subscription_id": cur_sub.lastrowid,
            },
        )
    return {
        "status": sub_status,
        "subscription_id": cur_sub.lastrowid,
        "plan": row["plan"],
        "label": row["label"],
        "display_badge": f"{row['plan'].capitalize()}, {row['label']}" if row["label"] else row["plan"].capitalize(),
        "discount_percent": row["discount_percent"],
        "final_amount_uzs": final_uzs,
        "payment_skipped": payment_skipped,
    }
