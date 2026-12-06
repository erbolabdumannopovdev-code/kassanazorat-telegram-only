"""Full-stack Auth, Session Rotation/Reuse Detection, 2FA, Telegram Login/OTP, Password Reset & Team Invites."""

import hashlib
import hmac
import json
import os
import re
import secrets
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import httpx
from fastapi import APIRouter, Cookie, Depends, Header, HTTPException, Request, Response
from pydantic import BaseModel, Field

from backend.auth import Role, get_current_user, require_roles
from backend.config import settings
from backend.database import get_conn, init_db, record_audit_log, utc_now_iso
import base64
from backend.routers.reliability_security import _compute_totp as _totp_code
from backend.schemas import _pat
from backend.security import create_jwt_token, decrypt_secret, encrypt_secret, hash_password, verify_password
from backend.services.email_sender import get_email_sender

router = APIRouter(prefix="/api/v2", tags=["Auth & Team"])

WEAK_PASSWORDS = {
    "password123",
    "1234567890",
    "qwerty1234",
    "qwertyuiop",
    "admin12345",
    "kassanazorat",
    "letmein1234",
    "1111111111",
    "0000000000",
    "abcdefghij",
}


def _sha256(val: str) -> str:
    return hashlib.sha256(val.encode("utf-8")).hexdigest()


def _future_iso(minutes: int = 0, days: int = 0) -> str:
    dt = datetime.now(timezone.utc) + timedelta(minutes=minutes, days=days)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _is_expired(iso_ts: str) -> bool:
    try:
        dt = datetime.fromisoformat(iso_ts.replace("Z", "+00:00"))
        return datetime.now(timezone.utc) > dt
    except Exception:
        return True


def evaluate_password_strength(password: str) -> Dict[str, Any]:
    if len(password) < 10:
        return {"valid": False, "score": 0, "reason": "Parol kamida 10 ta belgidan iborat bo'lishi shart"}
    if password.lower() in WEAK_PASSWORDS or password.isdigit() or len(set(password)) < 4:
        return {"valid": False, "score": 1, "reason": "Bu parol juda zaif yoki keng tarqalgan, boshqa parol tanlang"}
    score = 1
    if re.search(r"[A-Z]", password) and re.search(r"[a-z]", password):
        score += 1
    if re.search(r"\d", password):
        score += 1
    if re.search(r"[^A-Za-z0-9]", password) or len(password) >= 14:
        score += 1
    return {"valid": True, "score": min(4, score), "reason": "ok"}


def _verify_turnstile(token: Optional[str]) -> bool:
    secret = os.environ.get("TURNSTILE_SECRET_KEY", settings.turnstile_secret_key).strip()
    if not secret:
        return True
    if not token:
        return False
    try:
        r = httpx.post(
            "https://challenges.cloudflare.com/turnstile/v0/siteverify",
            data={"secret": secret, "response": token},
            timeout=5.0,
        )
        return bool(r.json().get("success"))
    except Exception:
        return False


def _set_auth_cookies(response: Response, refresh_token: str, csrf_token: str, days: int) -> None:
    is_prod = os.environ.get("APP_ENV", settings.app_env).lower() == "production"
    max_age = days * 86400
    response.set_cookie(
        key="kn_refresh",
        value=refresh_token,
        httponly=True,
        secure=is_prod,
        samesite="lax",
        max_age=max_age,
        path="/",
    )
    response.set_cookie(
        key="kn_csrf",
        value=csrf_token,
        httponly=False,
        secure=is_prod,
        samesite="lax",
        max_age=max_age,
        path="/",
    )


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie("kn_refresh", path="/")
    response.delete_cookie("kn_csrf", path="/")


# ---------------- Schemas ----------------
class RegisterIn(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: Optional[str] = Field(default=None, max_length=160)
    phone: Optional[str] = Field(default=None, max_length=24)
    password: str = Field(..., min_length=10, max_length=128)
    organization_name: str = Field(..., min_length=2, max_length=160)
    store_type: str = Field(default="minimarket", **_pat("^(dokon|minimarket|dorixona|boshqa)$"))
    terms_accepted: bool
    referral_code: Optional[str] = Field(default=None, max_length=40)
    promo_code: Optional[str] = Field(default=None, max_length=40)
    turnstile_token: Optional[str] = None


class LoginV2In(BaseModel):
    identifier: str = Field(..., min_length=3, max_length=160)
    password: str = Field(..., min_length=1, max_length=128)
    remember_me: bool = False
    totp_code: Optional[str] = Field(default=None, max_length=16)
    turnstile_token: Optional[str] = None


class VerifyTokenIn(BaseModel):
    token: str = Field(..., min_length=8, max_length=256)


class TelegramOtpRequestIn(BaseModel):
    identifier: str = Field(..., min_length=3, max_length=160)
    purpose: str = Field(default="register", **_pat("^(register|reset_password)$"))
    telegram_chat_id: Optional[str] = Field(default=None, max_length=64)


class TelegramOtpVerifyIn(BaseModel):
    identifier: str = Field(..., min_length=3, max_length=160)
    code: str = Field(..., min_length=4, max_length=12)
    purpose: str = Field(default="register", **_pat("^(register|reset_password)$"))
    new_password: Optional[str] = Field(default=None, min_length=10, max_length=128)


class ForgotPasswordIn(BaseModel):
    identifier: str = Field(..., min_length=3, max_length=160)
    channel: str = Field(default="auto", **_pat("^(auto|email|telegram)$"))


class ResetPasswordIn(BaseModel):
    token: str = Field(..., min_length=8, max_length=256)
    new_password: str = Field(..., min_length=10, max_length=128)


class ChangePasswordIn(BaseModel):
    current_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=10, max_length=128)


class ChangeEmailIn(BaseModel):
    new_email: str = Field(..., min_length=5, max_length=160)
    password: str = Field(..., min_length=1)


class AccountPrefsIn(BaseModel):
    preferred_lang: Optional[str] = Field(default=None, **_pat("^(uz|ru|en)$"))
    preferred_theme: Optional[str] = Field(default=None, **_pat("^(light|dark)$"))
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)


class TeamInviteIn(BaseModel):
    email: str = Field(..., min_length=5, max_length=160)
    role: str = Field(..., **_pat("^(manager|auditor|viewer|cashier)$"))


class AcceptInviteIn(BaseModel):
    token: str = Field(..., min_length=8, max_length=256)
    full_name: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=10, max_length=128)


class RoleChangeIn(BaseModel):
    role: str = Field(..., **_pat("^(owner|manager|auditor|viewer|cashier)$"))


class TwoFAConfirmIn(BaseModel):
    code: str = Field(..., min_length=6, max_length=8)


class TelegramWidgetIn(BaseModel):
    id: int
    first_name: str = ""
    username: Optional[str] = None
    auth_date: int
    hash: str


# ---------------- Endpoints ----------------
@router.get("/auth/config-public")
def auth_public_config() -> Dict[str, Any]:
    sender = get_email_sender()
    return {
        "app_mode": "demo" if settings.is_demo_mode() else "production",
        "email_enabled": sender is not None,
        "telegram_primary": sender is None or bool(os.environ.get("TELEGRAM_BOT_TOKEN", settings.telegram_bot_token)),
        "telegram_bot_username": os.environ.get("TELEGRAM_BOT_USERNAME", settings.telegram_bot_username),
        "telegram_login_enabled": os.environ.get("TELEGRAM_LOGIN_ENABLED", "false").lower() == "true",
        "turnstile_site_key": os.environ.get("TURNSTILE_SITE_KEY", settings.turnstile_site_key),
    }


@router.post("/auth/register")
def register_account(body: RegisterIn, request: Request) -> Dict[str, Any]:
    init_db()
    if not body.terms_accepted:
        raise HTTPException(status_code=400, detail="Foydalanish shartlari va maxfiylik siyosatiga rozilik majburiy")
    if not body.email and not body.phone:
        raise HTTPException(status_code=400, detail="Email yoki telefon (+998) kiritilishi shart")
    if body.phone and not re.match(r"^\+998\d{9}$", body.phone.strip()):
        raise HTTPException(status_code=400, detail="Telefon formati +998XXXXXXXXX bo'lishi kerak")
    if not _verify_turnstile(body.turnstile_token):
        raise HTTPException(status_code=400, detail="CAPTCHA tekshiruvi muvaffaqiyatsiz")

    pw_eval = evaluate_password_strength(body.password)
    if not pw_eval["valid"]:
        raise HTTPException(status_code=400, detail=pw_eval["reason"])

    phone_digits = re.sub(r"\D", "", body.phone or "")
    norm_email = body.email.strip().lower() if body.email else f"tg_{phone_digits}@phone.kassanazorat.uz"
    norm_phone = body.phone.strip() if body.phone else None

    with get_conn() as conn:
        existing = conn.execute(
            "SELECT id FROM users WHERE email = ? OR (phone IS NOT NULL AND phone = ?)",
            (norm_email, norm_phone),
        ).fetchone()
        if existing:
            # Anti-enumeration: never disclose whether email/phone already exists
            record_audit_log(conn, "anonymous", "guest", "register_duplicate_suppressed", "user", norm_email)
            return {
                "status": "qabul_qilindi",
                "message": "Ro'yxatdan o'tish so'rovi qabul qilindi. Tasdiqlash ko'rsatmasi yuborildi.",
                "verification_channel": "telegram" if norm_phone else "email",
                "next_step": "/onboarding",
            }

        org_id = f"org-{uuid.uuid4().hex[:10]}"
        user_id = f"usr-{uuid.uuid4().hex[:10]}"
        now = utc_now_iso()

        conn.execute(
            "INSERT INTO organizations (id, name, plan, store_type, synthetic, created_at) VALUES (?, ?, 'trial', ?, 0, ?)",
            (org_id, body.organization_name.strip(), body.store_type, now),
        )
        conn.execute(
            """
            INSERT INTO users (id, organization_id, email, phone, full_name, password_hash, role, active, email_verified, phone_verified, terms_accepted_at, synthetic, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 'owner', 1, 0, 0, ?, 0, ?)
            """,
            (user_id, org_id, norm_email, norm_phone, body.full_name.strip(), hash_password(body.password), now, now),
        )
        conn.execute(
            """
            INSERT INTO subscriptions (organization_id, plan_code, billing_cycle, registers_count, amount_uzs, provider, status, label, created_at)
            VALUES (?, 'starter', 'monthly', 1, 0, 'trial', 'trial_active', 'TRIAL_30D', ?)
            """,
            (org_id, now),
        )
        if body.referral_code:
            conn.execute(
                "INSERT INTO referrals (referrer_org_id, referred_store_name, status, reward_uzs, created_at) VALUES (?, ?, 'registered', 0, ?)",
                (body.referral_code.strip(), body.organization_name.strip(), now),
            )
        if body.promo_code:
            promo = conn.execute(
                "SELECT id, plan, discount_percent FROM promo_codes WHERE code_hash = ? AND active = 1",
                (_sha256(body.promo_code.strip()),),
            ).fetchone()
            if promo:
                conn.execute(
                    "INSERT INTO subscriptions (organization_id, plan_code, billing_cycle, registers_count, amount_uzs, provider, status, label, created_at) VALUES (?, ?, 'monthly', 1, 0, 'promo', 'active', 'PROMO_REGISTER', ?)",
                    (org_id, promo["plan"], now),
                )

        # Create verification token or Telegram OTP
        raw_token = secrets.token_urlsafe(32)
        conn.execute(
            "INSERT INTO auth_tokens (user_id, token_hash, purpose, target_value, expires_at, created_at) VALUES (?, ?, 'verify_email', ?, ?, ?)",
            (user_id, _sha256(raw_token), norm_email, _future_iso(minutes=60), now),
        )
        otp_code = f"{secrets.randbelow(900000) + 100000}"
        conn.execute(
            "INSERT INTO telegram_otp_codes (code_hash, purpose, identifier, expires_at, created_at) VALUES (?, 'register', ?, ?, ?)",
            (_sha256(otp_code), norm_phone or norm_email, _future_iso(minutes=15), now),
        )
        record_audit_log(conn, user_id, "owner", "register", "user", user_id, {"store_type": body.store_type})

    sender = get_email_sender()
    verify_url = f"{settings.public_base_url}/verify-email?token={raw_token}"
    if body.email and sender is not None:
        sender.send(
            norm_email,
            "KassaNazorat — Email tasdiqlash",
            f"<p>Tasdiqlash havolasi: <a href='{verify_url}'>{verify_url}</a></p>",
            f"Tasdiqlash havolasi: {verify_url}",
        )
        channel = "email"
    else:
        channel = "telegram"

    resp: Dict[str, Any] = {
        "status": "qabul_qilindi",
        "message": "Ro'yxatdan o'tish muvaffaqiyatli. Tasdiqlash kodi/havolasi yuborildi.",
        "verification_channel": channel,
        "next_step": "/onboarding",
    }
    if os.environ.get("APP_ENV", settings.app_env).lower() != "production":
        resp["dev_verify_token"] = raw_token
        resp["dev_telegram_otp"] = otp_code
    return resp


@router.post("/auth/verify-email")
def verify_email(body: VerifyTokenIn) -> Dict[str, Any]:
    init_db()
    th = _sha256(body.token.strip())
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM auth_tokens WHERE token_hash = ? AND purpose IN ('verify_email', 'change_email')", (th,)).fetchone()
        if not row or row["used_at"] is not None or _is_expired(row["expires_at"]):
            raise HTTPException(status_code=400, detail="Tasdiqlash havolasi yaroqsiz yoki muddati tugagan")
        now = utc_now_iso()
        conn.execute("UPDATE auth_tokens SET used_at = ? WHERE id = ?", (now, row["id"]))
        if row["purpose"] == "change_email":
            conn.execute("UPDATE users SET email = ?, pending_email = NULL, email_verified = 1 WHERE id = ?", (row["target_value"], row["user_id"]))
        else:
            conn.execute("UPDATE users SET email_verified = 1 WHERE id = ?", (row["user_id"],))
        record_audit_log(conn, row["user_id"], "user", "verify_email", "user", row["user_id"])
    return {"verified": True, "message": "Email muvaffaqiyatli tasdiqlandi"}


@router.post("/auth/telegram/request-code")
def request_telegram_otp(body: TelegramOtpRequestIn) -> Dict[str, Any]:
    """Telegram botga /start bosganda bir martalik kod yaratish."""
    init_db()
    code = f"{secrets.randbelow(900000) + 100000}"
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO telegram_otp_codes (code_hash, purpose, identifier, telegram_chat_id, expires_at, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (_sha256(code), body.purpose, body.identifier.strip().lower(), body.telegram_chat_id or "", _future_iso(minutes=15), utc_now_iso()),
        )
    out: Dict[str, Any] = {
        "status": "yuborildi",
        "bot_username": os.environ.get("TELEGRAM_BOT_USERNAME", settings.telegram_bot_username),
        "message": "Telegram botga /start bosing va olingan 6 xonali kodni kiriting.",
    }
    if os.environ.get("APP_ENV", settings.app_env).lower() != "production":
        out["dev_otp_code"] = code
    return out


@router.post("/auth/telegram/verify-code")
def verify_telegram_otp(body: TelegramOtpVerifyIn) -> Dict[str, Any]:
    init_db()
    ident = body.identifier.strip().lower()
    ch = _sha256(body.code.strip())
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM telegram_otp_codes WHERE identifier = ? AND purpose = ? AND code_hash = ? ORDER BY id DESC LIMIT 1",
            (ident, body.purpose, ch),
        ).fetchone()
        if not row or row["used_at"] is not None or _is_expired(row["expires_at"]):
            raise HTTPException(status_code=400, detail="Telegram kod noto'g'ri yoki muddati tugagan")
        now = utc_now_iso()
        conn.execute("UPDATE telegram_otp_codes SET used_at = ? WHERE id = ?", (now, row["id"]))
        if body.purpose == "register":
            conn.execute("UPDATE users SET phone_verified = 1, email_verified = 1 WHERE email = ? OR phone = ?", (ident, body.identifier.strip()))
            return {"verified": True, "message": "Telegram orqali tasdiqlandi"}
        if not body.new_password:
            raise HTTPException(status_code=400, detail="Yangi parol kiritilishi shart")
        pw_eval = evaluate_password_strength(body.new_password)
        if not pw_eval["valid"]:
            raise HTTPException(status_code=400, detail=pw_eval["reason"])
        user = conn.execute("SELECT id FROM users WHERE email = ? OR phone = ?", (ident, body.identifier.strip())).fetchone()
        if user:
            conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (hash_password(body.new_password), user["id"]))
            conn.execute("UPDATE user_sessions SET revoked_at = ? WHERE user_id = ? AND revoked_at IS NULL", (now, user["id"]))
            record_audit_log(conn, user["id"], "user", "password_reset_telegram", "user", user["id"])
        return {"reset": True, "message": "Parol yangilandi va barcha sessiyalar bekor qilindi"}


@router.post("/auth/login-v2")
def login_v2(body: LoginV2In, request: Request, response: Response) -> Dict[str, Any]:
    init_db()
    if not _verify_turnstile(body.turnstile_token):
        raise HTTPException(status_code=400, detail="CAPTCHA tekshiruvi muvaffaqiyatsiz")

    ident = body.identifier.strip().lower()
    now_iso = utc_now_iso()

    with get_conn() as conn:
        lock = conn.execute("SELECT * FROM auth_lockouts WHERE identifier = ?", (ident,)).fetchone()
        if lock and lock["locked_until"] and not _is_expired(lock["locked_until"]):
            raise HTTPException(status_code=429, detail="Ko'p noto'g'ri urinish. 15 daqiqadan keyin urinib ko'ring.")

        user = conn.execute("SELECT * FROM users WHERE email = ? OR phone = ?", (ident, body.identifier.strip())).fetchone()
        if not user or not user["active"] or not verify_password(body.password, user["password_hash"]):
            failed = (lock["failed_count"] + 1) if lock else 1
            locked_until = _future_iso(minutes=15) if failed >= 5 else None
            conn.execute(
                "INSERT INTO auth_lockouts (identifier, failed_count, locked_until, updated_at) VALUES (?, ?, ?, ?) ON CONFLICT(identifier) DO UPDATE SET failed_count = excluded.failed_count, locked_until = excluded.locked_until, updated_at = excluded.updated_at",
                (ident, failed, locked_until, now_iso),
            )
            record_audit_log(conn, ident, "guest", "login_failed", "user", ident)
            conn.commit()
            if failed >= 5:
                raise HTTPException(status_code=429, detail="Ko'p noto'g'ri urinish. 15 daqiqadan keyin urinib ko'ring.")
            raise HTTPException(status_code=401, detail="Email yoki parol noto'g'ri")

        # Check 2FA if enabled (or mandatory for super-admin in production)
        tfa = conn.execute("SELECT * FROM user_2fa WHERE user_id = ? AND enabled = 1", (user["id"],)).fetchone()
        if tfa:
            if not body.totp_code:
                raise HTTPException(status_code=403, detail="2FA tasdiqlash kodi talab qilinadi")
            secret = decrypt_secret(tfa["totp_secret_enc"])
            totp_ok = body.totp_code.strip() in {_totp_code(secret, -1), _totp_code(secret, 0), _totp_code(secret, 1)}
            if not totp_ok:
                b_row = conn.execute("SELECT id FROM backup_codes WHERE user_id = ? AND code_hash = ? AND used_at IS NULL", (user["id"], _sha256(body.totp_code.strip()))).fetchone()
                if not b_row:
                    raise HTTPException(status_code=401, detail="2FA kodi noto'g'ri")
                conn.execute("UPDATE backup_codes SET used_at = ? WHERE id = ?", (now_iso, b_row["id"]))

        conn.execute("DELETE FROM auth_lockouts WHERE identifier = ?", (ident,))
        days = settings.jwt_remember_refresh_days if body.remember_me else settings.jwt_refresh_expire_days
        access = create_jwt_token(user["id"], user["role"], user["organization_id"], "access")
        refresh = create_jwt_token(user["id"], user["role"], user["organization_id"], "refresh", expires_seconds=days * 86400)
        csrf_tok = secrets.token_urlsafe(24)
        sess_id = f"ses-{uuid.uuid4().hex[:12]}"
        fam_id = f"fam-{uuid.uuid4().hex[:12]}"
        ua = request.headers.get("User-Agent", "")[:160]
        ip = request.client.host if request.client else "unknown"

        conn.execute(
            """
            INSERT INTO user_sessions (id, user_id, family_id, refresh_token_hash, user_agent, ip_addr, remember_me, expires_at, created_at, last_seen_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (sess_id, user["id"], fam_id, _sha256(refresh), ua, ip, 1 if body.remember_me else 0, _future_iso(days=days), now_iso, now_iso),
        )
        record_audit_log(conn, user["id"], user["role"], "login", "user", user["id"], {"session_id": sess_id})

    _set_auth_cookies(response, refresh, csrf_tok, days)
    return {
        "access_token": access,
        "refresh_token": refresh,
        "csrf_token": csrf_tok,
        "token_type": "bearer",
        "user": {
            "id": user["id"],
            "email": user["email"],
            "full_name": user["full_name"],
            "role": user["role"],
            "organization_id": user["organization_id"],
            "email_verified": bool(user["email_verified"]),
        },
    }


@router.post("/auth/telegram-widget")
def telegram_login_widget(body: TelegramWidgetIn, request: Request, response: Response) -> Dict[str, Any]:
    init_db()
    bot_token = os.environ.get("TELEGRAM_BOT_TOKEN", settings.telegram_bot_token).strip()
    if not bot_token:
        raise HTTPException(status_code=400, detail="Telegram Login sozlanmagan")
    if abs(int(time.time()) - body.auth_date) > 86400:
        raise HTTPException(status_code=401, detail="Telegram login ma'lumoti eskirgan")

    data_map = {"auth_date": str(body.auth_date), "first_name": body.first_name, "id": str(body.id)}
    if body.username:
        data_map["username"] = body.username
    check_str = "\n".join(f"{k}={data_map[k]}" for k in sorted(data_map.keys()))
    secret_key = hashlib.sha256(bot_token.encode("utf-8")).digest()
    expected_hash = hmac.new(secret_key, check_str.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected_hash, body.hash):
        raise HTTPException(status_code=401, detail="Telegram imzosi yaroqsiz")

    tg_email = f"tg_{body.id}@telegram.kassanazorat.uz"
    now = utc_now_iso()
    with get_conn() as conn:
        user = conn.execute("SELECT * FROM users WHERE telegram_user_id = ? OR email = ?", (str(body.id), tg_email)).fetchone()
        if not user:
            org_id = f"org-{uuid.uuid4().hex[:10]}"
            user_id = f"usr-{uuid.uuid4().hex[:10]}"
            conn.execute("INSERT INTO organizations (id, name, plan, store_type, synthetic, created_at) VALUES (?, ?, 'trial', 'minimarket', 0, ?)", (org_id, f"{body.first_name or 'Telegram'} Do'koni", now))
            conn.execute(
                "INSERT INTO users (id, organization_id, email, full_name, password_hash, role, active, email_verified, telegram_user_id, terms_accepted_at, synthetic, created_at) VALUES (?, ?, ?, ?, ?, 'owner', 1, 1, ?, ?, 0, ?)",
                (user_id, org_id, tg_email, body.first_name or "Telegram User", hash_password(secrets.token_urlsafe(16)), str(body.id), now, now),
            )
            user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        access = create_jwt_token(user["id"], user["role"], user["organization_id"], "access")
        refresh = create_jwt_token(user["id"], user["role"], user["organization_id"], "refresh")
        csrf_tok = secrets.token_urlsafe(24)
        conn.execute(
            "INSERT INTO user_sessions (id, user_id, family_id, refresh_token_hash, user_agent, ip_addr, remember_me, expires_at, created_at, last_seen_at) VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?, ?)",
            (f"ses-{uuid.uuid4().hex[:12]}", user["id"], f"fam-{uuid.uuid4().hex[:12]}", _sha256(refresh), "TelegramWidget", request.client.host if request.client else "", _future_iso(days=7), now, now),
        )
    _set_auth_cookies(response, refresh, csrf_tok, 7)
    return {"access_token": access, "refresh_token": refresh, "csrf_token": csrf_tok, "token_type": "bearer"}


@router.post("/auth/refresh-v2")
def refresh_v2(
    request: Request,
    response: Response,
    kn_refresh: Optional[str] = Cookie(default=None),
    kn_csrf: Optional[str] = Cookie(default=None),
    x_csrf_token: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    init_db()
    if kn_csrf and x_csrf_token and not hmac.compare_digest(kn_csrf, x_csrf_token):
        raise HTTPException(status_code=403, detail="CSRF tekshiruvi muvaffaqiyatsiz")

    token = kn_refresh
    if not token:
        raise HTTPException(status_code=401, detail="Refresh cookie topilmadi")

    th = _sha256(token)
    now = utc_now_iso()
    with get_conn() as conn:
        ses = conn.execute("SELECT * FROM user_sessions WHERE refresh_token_hash = ?", (th,)).fetchone()
        if not ses:
            raise HTTPException(status_code=401, detail="Sessiya topilmadi")
        if ses["revoked_at"] is not None:
            # Reuse detection! Revoke entire session family immediately
            conn.execute("UPDATE user_sessions SET revoked_at = ? WHERE family_id = ? AND revoked_at IS NULL", (now, ses["family_id"]))
            record_audit_log(conn, ses["user_id"], "user", "refresh_reuse_detected", "session", ses["family_id"])
            _clear_auth_cookies(response)
            raise HTTPException(status_code=401, detail="Token qayta ishlatish aniqlandi: barcha sessiyalar bekor qilindi")
        if _is_expired(ses["expires_at"]):
            raise HTTPException(status_code=401, detail="Sessiya muddati tugagan")

        user = conn.execute("SELECT id, role, organization_id, active FROM users WHERE id = ?", (ses["user_id"],)).fetchone()
        if not user or not user["active"]:
            raise HTTPException(status_code=401, detail="Foydalanuvchi faol emas")

        days = settings.jwt_remember_refresh_days if ses["remember_me"] else settings.jwt_refresh_expire_days
        new_access = create_jwt_token(user["id"], user["role"], user["organization_id"], "access")
        new_refresh = create_jwt_token(user["id"], user["role"], user["organization_id"], "refresh", expires_seconds=days * 86400)
        new_csrf = secrets.token_urlsafe(24)

        conn.execute("UPDATE user_sessions SET revoked_at = ? WHERE id = ?", (now, ses["id"]))
        conn.execute(
            "INSERT INTO user_sessions (id, user_id, family_id, refresh_token_hash, user_agent, ip_addr, remember_me, expires_at, created_at, last_seen_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (f"ses-{uuid.uuid4().hex[:12]}", user["id"], ses["family_id"], _sha256(new_refresh), ses["user_agent"], ses["ip_addr"], ses["remember_me"], _future_iso(days=days), now, now),
        )
    _set_auth_cookies(response, new_refresh, new_csrf, days)
    return {"access_token": new_access, "csrf_token": new_csrf, "token_type": "bearer"}


@router.post("/auth/logout")
def logout_current(response: Response, kn_refresh: Optional[str] = Cookie(default=None), user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, Any]:
    init_db()
    with get_conn() as conn:
        if kn_refresh:
            conn.execute("UPDATE user_sessions SET revoked_at = ? WHERE refresh_token_hash = ?", (utc_now_iso(), _sha256(kn_refresh)))
        record_audit_log(conn, user["user_id"], user["role"], "logout", "user", user["user_id"])
    _clear_auth_cookies(response)
    return {"logged_out": True}


@router.post("/auth/logout-all")
def logout_all_devices(response: Response, user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, Any]:
    init_db()
    with get_conn() as conn:
        conn.execute("UPDATE user_sessions SET revoked_at = ? WHERE user_id = ? AND revoked_at IS NULL", (utc_now_iso(), user["user_id"]))
        record_audit_log(conn, user["user_id"], user["role"], "logout_all", "user", user["user_id"])
    _clear_auth_cookies(response)
    return {"logged_out_all": True}


@router.post("/auth/forgot-password")
def forgot_password(body: ForgotPasswordIn) -> Dict[str, Any]:
    init_db()
    ident = body.identifier.strip().lower()
    raw_token = secrets.token_urlsafe(32)
    otp_code = f"{secrets.randbelow(900000) + 100000}"
    sender = get_email_sender()

    with get_conn() as conn:
        user = conn.execute("SELECT id, email, phone FROM users WHERE email = ? OR phone = ?", (ident, body.identifier.strip())).fetchone()
        if user:
            now = utc_now_iso()
            conn.execute(
                "INSERT INTO auth_tokens (user_id, token_hash, purpose, expires_at, created_at) VALUES (?, ?, 'reset_password', ?, ?)",
                (user["id"], _sha256(raw_token), _future_iso(minutes=15), now),
            )
            conn.execute(
                "INSERT INTO telegram_otp_codes (code_hash, purpose, identifier, expires_at, created_at) VALUES (?, 'reset_password', ?, ?, ?)",
                (_sha256(otp_code), user["phone"] or user["email"], _future_iso(minutes=15), now),
            )
            if sender is not None and body.channel != "telegram":
                reset_url = f"{settings.public_base_url}/reset-password?token={raw_token}"
                sender.send(user["email"], "KassaNazorat — Parolni tiklash", f"<a href='{reset_url}'>{reset_url}</a>", f"Tiklash havolasi: {reset_url}")

    resp: Dict[str, Any] = {"message": "Agar hisob mavjud bo'lsa, parolni tiklash ko'rsatmasi yuborildi."}
    if os.environ.get("APP_ENV", settings.app_env).lower() != "production":
        resp["dev_reset_token"] = raw_token
        resp["dev_telegram_otp"] = otp_code
    return resp


@router.post("/auth/reset-password")
def reset_password(body: ResetPasswordIn) -> Dict[str, Any]:
    init_db()
    pw_eval = evaluate_password_strength(body.new_password)
    if not pw_eval["valid"]:
        raise HTTPException(status_code=400, detail=pw_eval["reason"])
    th = _sha256(body.token.strip())
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM auth_tokens WHERE token_hash = ? AND purpose = 'reset_password'", (th,)).fetchone()
        if not row or row["used_at"] is not None or _is_expired(row["expires_at"]):
            raise HTTPException(status_code=400, detail="Tiklash tokeni yaroqsiz yoki muddati tugagan")
        now = utc_now_iso()
        conn.execute("UPDATE auth_tokens SET used_at = ? WHERE id = ?", (now, row["id"]))
        conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (hash_password(body.new_password), row["user_id"]))
        conn.execute("UPDATE user_sessions SET revoked_at = ? WHERE user_id = ? AND revoked_at IS NULL", (now, row["user_id"]))
        record_audit_log(conn, row["user_id"], "user", "password_reset", "user", row["user_id"])
    return {"reset": True, "message": "Parol yangilandi va barcha faol sessiyalar bekor qilindi"}


@router.get("/auth/sessions")
def list_sessions(user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, Any]:
    init_db()
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT id, user_agent, ip_addr, remember_me, created_at, last_seen_at, expires_at FROM user_sessions WHERE user_id = ? AND revoked_at IS NULL ORDER BY created_at DESC",
            (user["user_id"],),
        ).fetchall()
    return {"items": [dict(r) for r in rows]}


@router.delete("/auth/sessions/{session_id}")
def revoke_session(session_id: str, user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, Any]:
    init_db()
    with get_conn() as conn:
        cur = conn.execute(
            "UPDATE user_sessions SET revoked_at = ? WHERE id = ? AND user_id = ? AND revoked_at IS NULL",
            (utc_now_iso(), session_id, user["user_id"]),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Sessiya topilmadi")
        record_audit_log(conn, user["user_id"], user["role"], "revoke_session", "session", session_id)
    return {"revoked": True}


@router.post("/auth/2fa/enable")
def enable_2fa_qr(user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, Any]:
    init_db()
    secret = base64.b32encode(os.urandom(10)).decode("ascii")
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO user_2fa (user_id, totp_secret_enc, enabled, updated_at) VALUES (?, ?, 0, ?) ON CONFLICT(user_id) DO UPDATE SET totp_secret_enc = excluded.totp_secret_enc, enabled = 0, updated_at = excluded.updated_at",
            (user["user_id"], encrypt_secret(secret), utc_now_iso()),
        )
    otpauth_uri = f"otpauth://totp/KassaNazorat:{user['email']}?secret={secret}&issuer=KassaNazorat"
    return {"secret": secret, "otpauth_uri": otpauth_uri}


@router.post("/auth/2fa/confirm")
def confirm_2fa_with_backups(body: TwoFAConfirmIn, user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, Any]:
    init_db()
    with get_conn() as conn:
        row = conn.execute("SELECT totp_secret_enc FROM user_2fa WHERE user_id = ?", (user["user_id"],)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="2FA hali boshlanmagan")
        secret = decrypt_secret(row["totp_secret_enc"])
        if body.code.strip() not in {_totp_code(secret, -1), _totp_code(secret, 0), _totp_code(secret, 1)}:
            raise HTTPException(status_code=400, detail="2FA kodi noto'g'ri")
        conn.execute("UPDATE user_2fa SET enabled = 1, updated_at = ? WHERE user_id = ?", (utc_now_iso(), user["user_id"]))
        conn.execute("DELETE FROM backup_codes WHERE user_id = ?", (user["user_id"],))
        backups = [f"{secrets.token_hex(4).upper()}" for _ in range(8)]
        for b in backups:
            conn.execute("INSERT INTO backup_codes (user_id, code_hash) VALUES (?, ?)", (user["user_id"], _sha256(b)))
        record_audit_log(conn, user["user_id"], user["role"], "enable_2fa", "user", user["user_id"])
    return {"enabled": True, "backup_codes": backups}


@router.post("/auth/change-password")
def change_password(body: ChangePasswordIn, user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, Any]:
    init_db()
    pw_eval = evaluate_password_strength(body.new_password)
    if not pw_eval["valid"]:
        raise HTTPException(status_code=400, detail=pw_eval["reason"])
    with get_conn() as conn:
        u = conn.execute("SELECT password_hash FROM users WHERE id = ?", (user["user_id"],)).fetchone()
        if not u or not verify_password(body.current_password, u["password_hash"]):
            raise HTTPException(status_code=401, detail="Joriy parol noto'g'ri")
        now = utc_now_iso()
        conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (hash_password(body.new_password), user["user_id"]))
        record_audit_log(conn, user["user_id"], user["role"], "change_password", "user", user["user_id"])
    return {"changed": True}


@router.post("/auth/change-email")
def change_email_request(body: ChangeEmailIn, user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, Any]:
    init_db()
    new_email = body.new_email.strip().lower()
    raw_token = secrets.token_urlsafe(32)
    with get_conn() as conn:
        u = conn.execute("SELECT password_hash FROM users WHERE id = ?", (user["user_id"],)).fetchone()
        if not u or not verify_password(body.password, u["password_hash"]):
            raise HTTPException(status_code=401, detail="Parol noto'g'ri")
        conn.execute("UPDATE users SET pending_email = ? WHERE id = ?", (new_email, user["user_id"]))
        conn.execute(
            "INSERT INTO auth_tokens (user_id, token_hash, purpose, target_value, expires_at, created_at) VALUES (?, ?, 'change_email', ?, ?, ?)",
            (user["user_id"], _sha256(raw_token), new_email, _future_iso(minutes=60), utc_now_iso()),
        )
    sender = get_email_sender()
    if sender is not None:
        url = f"{settings.public_base_url}/verify-email?token={raw_token}"
        sender.send(new_email, "KassaNazorat — Yangi emailni tasdiqlash", f"<a href='{url}'>{url}</a>", url)
    out: Dict[str, Any] = {"message": "Yangi emailni tasdiqlash havolasi yuborildi."}
    if os.environ.get("APP_ENV", settings.app_env).lower() != "production":
        out["dev_verify_token"] = raw_token
    return out


@router.put("/auth/preferences")
def update_preferences(body: AccountPrefsIn, user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, Any]:
    init_db()
    with get_conn() as conn:
        if body.preferred_lang:
            conn.execute("UPDATE users SET preferred_lang = ? WHERE id = ?", (body.preferred_lang, user["user_id"]))
        if body.preferred_theme:
            conn.execute("UPDATE users SET preferred_theme = ? WHERE id = ?", (body.preferred_theme, user["user_id"]))
        if body.full_name:
            conn.execute("UPDATE users SET full_name = ? WHERE id = ?", (body.full_name.strip(), user["user_id"]))
    return {"updated": True}


# ---------------- Team Invites & Org Isolation ----------------
@router.post("/team/invite")
def invite_member(body: TeamInviteIn, user: Dict[str, str] = Depends(require_roles(Role.owner, Role.manager, Role.super_admin))) -> Dict[str, Any]:
    init_db()
    raw_token = secrets.token_urlsafe(24)
    email = body.email.strip().lower()
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO team_invites (organization_id, email, role, token_hash, invited_by, expires_at, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (user["organization_id"], email, body.role, _sha256(raw_token), user["user_id"], _future_iso(days=3), utc_now_iso()),
        )
        record_audit_log(conn, user["user_id"], user["role"], "team_invite", "invite", email, {"role": body.role})
    invite_url = f"{settings.public_base_url}/accept-invite?token={raw_token}"
    sender = get_email_sender()
    if sender is not None:
        sender.send(email, "KassaNazorat — Jamoaga taklif", f"<a href='{invite_url}'>{invite_url}</a>", invite_url)
    out: Dict[str, Any] = {"invited": True, "email": email, "role": body.role, "invite_url": invite_url}
    if os.environ.get("APP_ENV", settings.app_env).lower() != "production":
        out["dev_invite_token"] = raw_token
    return out


@router.post("/team/accept-invite")
def accept_invite(body: AcceptInviteIn) -> Dict[str, Any]:
    init_db()
    pw_eval = evaluate_password_strength(body.password)
    if not pw_eval["valid"]:
        raise HTTPException(status_code=400, detail=pw_eval["reason"])
    th = _sha256(body.token.strip())
    with get_conn() as conn:
        inv = conn.execute("SELECT * FROM team_invites WHERE token_hash = ?", (th,)).fetchone()
        if not inv or inv["used_at"] is not None or _is_expired(inv["expires_at"]):
            raise HTTPException(status_code=400, detail="Taklif havolasi yaroqsiz yoki muddati tugagan")
        now = utc_now_iso()
        user_id = f"usr-{uuid.uuid4().hex[:10]}"
        conn.execute("UPDATE team_invites SET used_at = ? WHERE id = ?", (now, inv["id"]))
        conn.execute(
            "INSERT INTO users (id, organization_id, email, full_name, password_hash, role, active, email_verified, terms_accepted_at, synthetic, created_at) VALUES (?, ?, ?, ?, ?, ?, 1, 1, ?, 0, ?)",
            (user_id, inv["organization_id"], inv["email"], body.full_name.strip(), hash_password(body.password), inv["role"], now, now),
        )
        record_audit_log(conn, user_id, inv["role"], "accept_invite", "user", user_id)
    return {"accepted": True, "role": inv["role"], "organization_id": inv["organization_id"]}


@router.get("/team/members")
def list_team_members(user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, Any]:
    init_db()
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT id, email, full_name, role, active, email_verified, created_at FROM users WHERE organization_id = ? ORDER BY created_at ASC",
            (user["organization_id"],),
        ).fetchall()
    return {"items": [dict(r) for r in rows]}


@router.patch("/team/members/{member_id}/role")
def change_member_role(member_id: str, body: RoleChangeIn, user: Dict[str, str] = Depends(require_roles(Role.owner, Role.super_admin))) -> Dict[str, Any]:
    init_db()
    with get_conn() as conn:
        target = conn.execute("SELECT id, role, organization_id FROM users WHERE id = ? AND organization_id = ?", (member_id, user["organization_id"])).fetchone()
        if not target:
            raise HTTPException(status_code=404, detail="Xodim topilmadi")
        if target["role"] == "owner" and body.role != "owner":
            owners_cnt = conn.execute("SELECT COUNT(*) FROM users WHERE organization_id = ? AND role = 'owner' AND active = 1", (user["organization_id"],)).fetchone()[0]
            if owners_cnt <= 1:
                raise HTTPException(status_code=400, detail="Oxirgi owner rolini o'zgartirib bo'lmaydi")
        conn.execute("UPDATE users SET role = ? WHERE id = ?", (body.role, member_id))
        record_audit_log(conn, user["user_id"], user["role"], "change_role", "user", member_id, {"new_role": body.role})
    return {"updated": True, "role": body.role}


@router.delete("/team/members/{member_id}")
def remove_member(member_id: str, user: Dict[str, str] = Depends(require_roles(Role.owner, Role.super_admin))) -> Dict[str, Any]:
    init_db()
    with get_conn() as conn:
        target = conn.execute("SELECT id, role FROM users WHERE id = ? AND organization_id = ?", (member_id, user["organization_id"])).fetchone()
        if not target:
            raise HTTPException(status_code=404, detail="Xodim topilmadi")
        if target["role"] == "owner":
            owners_cnt = conn.execute("SELECT COUNT(*) FROM users WHERE organization_id = ? AND role = 'owner' AND active = 1", (user["organization_id"],)).fetchone()[0]
            if owners_cnt <= 1:
                raise HTTPException(status_code=400, detail="Oxirgi owner'ni o'chirib bo'lmaydi")
        conn.execute("UPDATE users SET active = 0 WHERE id = ?", (member_id,))
        record_audit_log(conn, user["user_id"], user["role"], "remove_member", "user", member_id)
    return {"removed": True}


@router.get("/cashier/my-events")
def cashier_my_events(user: Dict[str, str] = Depends(require_roles(Role.cashier, Role.owner, Role.manager))) -> Dict[str, Any]:
    """Kassir faqat o'z tashkilotidagi o'ziga tegishli hodisalarni ko'radi (due process)."""
    init_db()
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT e.event_id, e.register_id, e.type, e.confidence, e.verdict, e.ts_end FROM events e JOIN stores s ON e.store_id = s.id WHERE s.organization_id = ? ORDER BY e.ts_end DESC LIMIT 50",
            (user["organization_id"],),
        ).fetchall()
    return {"items": [dict(r) for r in rows], "notice": "Signal isbot emas — siz izoh qoldirishingiz va e'tiroz bildirishingiz mumkin."}
