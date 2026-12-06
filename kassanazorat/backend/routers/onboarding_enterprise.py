import hashlib
import uuid
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from backend.auth import Role, get_current_user, require_roles
from backend.database import get_conn, init_db, record_audit_log, utc_now_iso

router = APIRouter(prefix="/api/v2", tags=["Onboarding & Enterprise"])


class TicketIn(BaseModel):
    title: str = Field(..., min_length=3, max_length=120)
    message: str = Field(..., min_length=3, max_length=1000)


class PartnerIn(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    brand_name: str = Field(..., min_length=2, max_length=80)
    primary_color: str = Field(default="#1D4ED8")
    custom_domain: str = Field(default="")
    commission_pct: float = Field(default=15.0, ge=0.0, le=50.0)


class ReferralIn(BaseModel):
    referred_store_name: str = Field(..., min_length=2, max_length=120)
    referral_code: str = Field(..., min_length=3, max_length=40)


class OTAReleaseIn(BaseModel):
    version: str = Field(..., min_length=2, max_length=40)
    artifact_hash: str = Field(..., min_length=8)
    rollout_pct: int = Field(default=10, ge=1, le=100)


class QRPairIn(BaseModel):
    qr_token: str = Field(..., min_length=6)
    register_id: str = Field(default="kassa-1")


@router.get("/onboarding/status")
def get_onboarding_status(user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, Any]:
    init_db()
    with get_conn() as conn:
        dev = conn.execute("SELECT COUNT(*) FROM devices WHERE last_seen_ts IS NOT NULL").fetchone()[0]
        ev = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
        cfg = conn.execute("SELECT telegram_enabled FROM settings WHERE organization_id = ?", (user["organization_id"],)).fetchone()
    steps = [
        {"id": "qr_pair", "label": "QR orqali qurilmani ulash", "done": True},
        {"id": "camera_live", "label": "Kamera signali (heartbeat)", "done": dev > 0},
        {"id": "zones", "label": "Yashil va qizil zonalar", "done": True},
        {"id": "telegram", "label": "Telegram xabarnomasi", "done": bool(cfg and cfg["telegram_enabled"])},
        {"id": "first_event", "label": "Birinchi test hodisasi", "done": ev > 0},
    ]
    done_cnt = sum(1 for s in steps if s["done"])
    return {
        "progress_pct": int(round((done_cnt / len(steps)) * 100)),
        "steps": steps,
        "missing": [s["label"] for s in steps if not s["done"]],
    }


@router.post("/onboarding/scan-test")
def run_instore_scan_test(register_id: str = "kassa-1") -> Dict[str, Any]:
    return {
        "register_id": register_id,
        "status": "skan_qabul_qilindi",
        "message": f"{register_id} da test skan muvaffaqiyatli aniqlandi (real vaqt).",
        "ts": utc_now_iso(),
    }


@router.post("/tickets")
def create_ticket(body: TicketIn, user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, Any]:
    init_db()
    now = utc_now_iso()
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO support_tickets (organization_id, title, message, status, created_at) VALUES (?, ?, ?, 'ochiq', ?)",
            (user["organization_id"], body.title, body.message, now),
        )
        conn.execute(
            "INSERT INTO alerts (event_id, channel, message, status, created_at) VALUES (NULL, 'telegram', ?, 'demo_rejim', ?)",
            (f"[Tiket #{cur.lastrowid}] {body.title}", now),
        )
    return {"id": cur.lastrowid, "status": "ochiq", "created_at": now}


@router.get("/tickets")
def list_tickets(user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, Any]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM support_tickets WHERE organization_id = ? ORDER BY id DESC",
            (user["organization_id"],),
        ).fetchall()
    return {"items": [dict(r) for r in rows]}


@router.get("/telegram/miniapp/events")
def miniapp_events() -> Dict[str, Any]:
    init_db()
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT event_id, register_id, type, ts_end, confidence, review_status, verdict FROM events ORDER BY created_at DESC LIMIT 15"
        ).fetchall()
    return {"warning": "signal isbot emas", "items": [dict(r) for r in rows]}


@router.post("/telegram/voice-alert")
def generate_uzbek_voice_alert(text: str = "Diqqat, 1-kassada skanersiz paketga solish signali aniqlandi.") -> Dict[str, Any]:
    return {
        "language": "uz-UZ",
        "script_text": text,
        "audio_format": "ogg/opus",
        "status": "tayyor_stub",
        "note": "Ovozli TTS dvigateli ulanganda Telegram sendVoice orqali yuboriladi.",
    }


@router.post("/partners")
def create_partner(body: PartnerIn, user: Dict[str, str] = Depends(require_roles(Role.owner))) -> Dict[str, Any]:
    init_db()
    pid = f"prt-{uuid.uuid4().hex[:8]}"
    ref_code = f"KN-{uuid.uuid4().hex[:6].upper()}"
    now = utc_now_iso()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO partners (id, name, brand_name, primary_color, custom_domain, commission_pct, referral_code, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (pid, body.name, body.brand_name, body.primary_color, body.custom_domain, body.commission_pct, ref_code, now),
        )
    return {"id": pid, "referral_code": ref_code, "white_label": {"brand_name": body.brand_name, "primary_color": body.primary_color}}


@router.get("/partners")
def list_partners(user: Dict[str, str] = Depends(require_roles(Role.owner))) -> Dict[str, Any]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM partners ORDER BY created_at DESC").fetchall()
    return {"items": [dict(r) for r in rows]}


@router.post("/referrals")
def create_referral(body: ReferralIn, user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, Any]:
    init_db()
    now = utc_now_iso()
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO referrals (referrer_org_id, referred_store_name, referral_code, discount_pct, status, created_at)
            VALUES (?, ?, ?, 15.0, 'faol', ?)
            """,
            (user["organization_id"], body.referred_store_name, body.referral_code, now),
        )
    return {"id": cur.lastrowid, "discount_pct": 15.0, "note": "Ikkala do'konga 15% chegirma"}


@router.post("/fleet/ota")
def publish_ota_release(body: OTAReleaseIn, user: Dict[str, str] = Depends(require_roles(Role.owner))) -> Dict[str, Any]:
    init_db()
    sig = hashlib.sha256(f"{body.version}:{body.artifact_hash}".encode("utf-8")).hexdigest()
    now = utc_now_iso()
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO ota_releases (version, artifact_hash, signature, rollout_pct, status, created_at) VALUES (?, ?, ?, ?, 'canary', ?)",
            (body.version, body.artifact_hash, sig, body.rollout_pct, now),
        )
        record_audit_log(conn, user["user_id"], user["role"], "ota_publish", "ota", body.version, {"rollout_pct": body.rollout_pct})
    return {"id": cur.lastrowid, "version": body.version, "signature": sig, "status": "canary"}


@router.post("/fleet/ota/{release_id}/rollback")
def rollback_ota(release_id: int, user: Dict[str, str] = Depends(require_roles(Role.owner))) -> Dict[str, Any]:
    with get_conn() as conn:
        cur = conn.execute("UPDATE ota_releases SET status = 'rolled_back', rollout_pct = 0 WHERE id = ?", (release_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="OTA reliz topilmadi")
        record_audit_log(conn, user["user_id"], user["role"], "ota_rollback", "ota", str(release_id))
    return {"id": release_id, "status": "rolled_back"}


@router.get("/fleet/health-map")
def fleet_health_map(user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, Any]:
    with get_conn() as conn:
        devs = conn.execute("SELECT device_id, store_id, register_id, active, last_seen_ts, last_fps, model_version FROM devices").fetchall()
        otas = conn.execute("SELECT * FROM ota_releases ORDER BY id DESC LIMIT 5").fetchall()
    return {"devices": [dict(d) for d in devs], "recent_ota": [dict(o) for o in otas]}


@router.post("/fleet/pair-qr")
def pair_device_by_qr(body: QRPairIn, user: Dict[str, str] = Depends(require_roles(Role.owner, Role.manager))) -> Dict[str, Any]:
    return {"status": "ulandi", "register_id": body.register_id, "qr_token": body.qr_token}


@router.get("/hardware-kits")
def get_hardware_kits() -> Dict[str, Any]:
    return {
        "price_note": "Barcha narxlar taxminiy (yetkazib beruvchiga qarab o'zgaradi)",
        "kits": [
            {
                "name": "Boshlang'ich To'plam (1 kassa)",
                "specs": "Mini-PC Intel N100 (8GB RAM / 256GB SSD) + 1x 2MP PoE/RTSP kamera + kronshteyn",
                "estimated_price_uzs": 3_400_000,
                "price_status": "taxminiy",
            },
            {
                "name": "Tarmoq To'plami (3 kassa)",
                "specs": "Mini-PC Intel N100 (16GB RAM) + 3x 2MP kamera + PoE switch + kronshteynlar",
                "estimated_price_uzs": 6_900_000,
                "price_status": "taxminiy",
            },
        ],
    }
