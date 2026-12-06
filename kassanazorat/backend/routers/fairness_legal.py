import hashlib
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from backend.auth import Role, get_current_user, require_roles
from backend.database import get_conn, init_db, record_audit_log, utc_now_iso

router = APIRouter(prefix="/api/v2", tags=["Fairness & Legal"])


class AppealCreateIn(BaseModel):
    event_id: str = Field(..., min_length=1)
    cashier_id: str = Field(default="csh-01")
    cashier_comment: str = Field(..., min_length=3, max_length=600)


class AppealDecisionIn(BaseModel):
    owner_decision: str = Field(..., min_length=2, max_length=40)
    owner_comment: Optional[str] = Field(default=None, max_length=500)


class BonusConfigIn(BaseModel):
    cashier_id: str = Field(..., min_length=1)
    clean_shifts_delta: int = Field(default=1, ge=0, le=30)
    bonus_per_clean_shift_uzs: float = Field(default=50000.0, ge=0.0)


class ConsentSignIn(BaseModel):
    cashier_id: str = Field(..., min_length=1)
    document_version: str = Field(default="v1.0-uz")
    signed_name: str = Field(..., min_length=2, max_length=120)


@router.post("/cashiers/appeals")
def create_cashier_appeal(body: AppealCreateIn) -> Dict[str, Any]:
    """Kassir o'ziga tegishli hodisa yuzasidan izoh qoldiradi (due process)."""
    init_db()
    now = utc_now_iso()
    with get_conn() as conn:
        ev = conn.execute("SELECT event_id FROM events WHERE event_id = ?", (body.event_id,)).fetchone()
        if not ev:
            raise HTTPException(status_code=404, detail="Hodisa topilmadi")
        cur = conn.execute(
            """
            INSERT INTO cashier_appeals (event_id, cashier_id, cashier_comment, status, created_at)
            VALUES (?, ?, ?, 'kutilmoqda', ?)
            """,
            (body.event_id, body.cashier_id, body.cashier_comment, now),
        )
        record_audit_log(conn, body.cashier_id, "cashier", "cashier_appeal", "event", body.event_id)
    return {
        "id": cur.lastrowid,
        "status": "kutilmoqda",
        "warning": "signal isbot emas",
        "created_at": now,
    }


@router.get("/cashiers/appeals")
def list_cashier_appeals() -> Dict[str, Any]:
    init_db()
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM cashier_appeals ORDER BY id DESC LIMIT 100").fetchall()
    return {"warning": "signal isbot emas", "items": [dict(r) for r in rows]}


@router.post("/cashiers/appeals/{appeal_id}/decide")
def decide_cashier_appeal(
    appeal_id: int,
    body: AppealDecisionIn,
    user: Dict[str, str] = Depends(require_roles(Role.owner, Role.manager)),
) -> Dict[str, Any]:
    init_db()
    now = utc_now_iso()
    with get_conn() as conn:
        cur = conn.execute(
            """
            UPDATE cashier_appeals
            SET owner_decision = ?, owner_comment = ?, status = 'hal_qilindi', decided_at = ?
            WHERE id = ?
            """,
            (body.owner_decision, body.owner_comment, now, appeal_id),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Murojaat topilmadi")
        record_audit_log(
            conn,
            user["user_id"],
            user["role"],
            "decide_appeal",
            "cashier_appeal",
            str(appeal_id),
            {"decision": body.owner_decision},
        )
    return {"id": appeal_id, "status": "hal_qilindi", "owner_decision": body.owner_decision}


@router.get("/cashiers/motivation")
def get_cashier_motivation() -> Dict[str, Any]:
    init_db()
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT c.id AS cashier_id, c.full_name, c.code,
                   COALESCE(b.clean_shifts_streak, 0) AS clean_shifts_streak,
                   COALESCE(b.bonus_per_clean_shift_uzs, 50000) AS bonus_per_clean_shift_uzs,
                   COALESCE(b.total_bonus_uzs, 0) AS total_bonus_uzs
            FROM cashiers c
            LEFT JOIN cashier_bonuses b ON b.cashier_id = c.id
            ORDER BY c.code ASC
            """
        ).fetchall()
    return {"warning": "signal isbot emas", "items": [dict(r) for r in rows]}


@router.post("/cashiers/motivation/configure")
def configure_cashier_motivation(
    body: BonusConfigIn,
    user: Dict[str, str] = Depends(require_roles(Role.owner)),
) -> Dict[str, Any]:
    init_db()
    now = utc_now_iso()
    with get_conn() as conn:
        existing = conn.execute(
            "SELECT clean_shifts_streak FROM cashier_bonuses WHERE cashier_id = ?", (body.cashier_id,)
        ).fetchone()
        new_streak = (existing["clean_shifts_streak"] if existing else 0) + body.clean_shifts_delta
        total_bonus = new_streak * body.bonus_per_clean_shift_uzs
        conn.execute(
            """
            INSERT INTO cashier_bonuses (cashier_id, clean_shifts_streak, bonus_per_clean_shift_uzs, total_bonus_uzs, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(cashier_id) DO UPDATE SET
                clean_shifts_streak = excluded.clean_shifts_streak,
                bonus_per_clean_shift_uzs = excluded.bonus_per_clean_shift_uzs,
                total_bonus_uzs = excluded.total_bonus_uzs,
                updated_at = excluded.updated_at
            """,
            (body.cashier_id, new_streak, body.bonus_per_clean_shift_uzs, total_bonus, now),
        )
        record_audit_log(conn, user["user_id"], user["role"], "update_cashier_bonus", "cashier", body.cashier_id, {"streak": new_streak})
    return {"cashier_id": body.cashier_id, "clean_shifts_streak": new_streak, "total_bonus_uzs": total_bonus}


@router.post("/legal/consents")
def sign_consent(body: ConsentSignIn, request: Request) -> Dict[str, Any]:
    init_db()
    now = utc_now_iso()
    sig_hash = hashlib.sha256(f"{body.cashier_id}|{body.signed_name}|{body.document_version}|{now}".encode("utf-8")).hexdigest()
    ip_addr = request.client.host if request.client else "unknown"
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO consent_records (organization_id, cashier_id, document_version, signed_name, signature_hash, ip_addr, signed_at)
            VALUES ('org-demo-01', ?, ?, ?, ?, ?, ?)
            """,
            (body.cashier_id, body.document_version, body.signed_name, sig_hash, ip_addr, now),
        )
        record_audit_log(conn, body.cashier_id, "cashier", "sign_consent", "consent", str(cur.lastrowid), {"signature_hash": sig_hash})
    return {"id": cur.lastrowid, "signature_hash": sig_hash, "signed_at": now}


@router.get("/legal/consents")
def list_consents(user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, Any]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM consent_records ORDER BY id DESC").fetchall()
    return {"items": [dict(r) for r in rows]}


@router.get("/legal/templates")
def get_legal_templates() -> Dict[str, Any]:
    return {
        "legal_disclaimer": "Yuridik maslahat emas — qo'llashdan oldin yurist bilan tekshirilsin.",
        "sla_target_uptime_pct": 99.5,
        "localization_options": ["local_cloud_uz", "on_prem_store_server"],
        "templates": ["DPA (UZ/RU)", "Xizmat shartnomasi (UZ/RU)", "Kassir xabardorlik roziligi"],
    }
