import base64
import hashlib
import hmac
import os
import shutil
import sqlite3
import struct
import time
from pathlib import Path
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from backend.auth import Role, get_current_user, require_roles
from backend.database import get_conn, get_db_path, init_db, record_audit_log, utc_now_iso, verify_audit_chain
from backend.security import decrypt_secret, encrypt_secret

router = APIRouter(prefix="/api/v2", tags=["Reliability & Security"])


class TwoFAVerifyIn(BaseModel):
    code: str = Field(..., min_length=6, max_length=6)


def _compute_totp(secret_b32: str, counter_offset: int = 0) -> str:
    key = base64.b32decode(secret_b32.upper())
    counter = int(time.time() // 30) + counter_offset
    msg = struct.pack(">Q", counter)
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code_int = (struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF) % 1_000_000
    return f"{code_int:06d}"


@router.get("/security/audit-verify")
def verify_audit_log_chain(user: Dict[str, str] = Depends(require_roles(Role.owner, Role.auditor))) -> Dict[str, Any]:
    with get_conn() as conn:
        return verify_audit_chain(conn)


@router.post("/security/2fa/setup")
def setup_2fa(user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, Any]:
    init_db()
    secret_b32 = base64.b32encode(os.urandom(20)).decode("ascii")
    with get_conn() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO user_2fa (user_id, totp_secret_enc, enabled, updated_at)
            VALUES (?, ?, 0, ?)
            """,
            (user["user_id"], encrypt_secret(secret_b32), utc_now_iso()),
        )
    return {
        "secret_base32": secret_b32,
        "otpauth_uri": f"otpauth://totp/KassaNazorat:{user['email']}?secret={secret_b32}&issuer=KassaNazorat",
    }


@router.post("/security/2fa/verify")
def verify_2fa(body: TwoFAVerifyIn, user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute("SELECT totp_secret_enc FROM user_2fa WHERE user_id = ?", (user["user_id"],)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="2FA hali sozlanmagan")
        secret_b32 = decrypt_secret(row["totp_secret_enc"])
        valid = any(hmac.compare_digest(body.code, _compute_totp(secret_b32, off)) for off in (-1, 0, 1))
        if not valid:
            raise HTTPException(status_code=401, detail="TOTP kodi noto'g'ri")
        conn.execute("UPDATE user_2fa SET enabled = 1, updated_at = ? WHERE user_id = ?", (utc_now_iso(), user["user_id"]))
        record_audit_log(conn, user["user_id"], user["role"], "enable_2fa", "user", user["user_id"])
    return {"enabled": True}


@router.post("/ops/backup")
def create_and_verify_backup(user: Dict[str, str] = Depends(require_roles(Role.owner))) -> Dict[str, Any]:
    src = Path(get_db_path())
    if not src.exists():
        raise HTTPException(status_code=404, detail="Baza fayli topilmadi")
    bdir = src.parent / "backups"
    bdir.mkdir(parents=True, exist_ok=True)
    dst = bdir / f"backup_{int(time.time())}.db"
    shutil.copy2(src, dst)
    with sqlite3.connect(str(dst)) as check_conn:
        res = check_conn.execute("PRAGMA integrity_check").fetchone()[0]
    return {"status": "ok", "backup_file": dst.name, "integrity_check": res}


@router.get("/ops/slo")
def get_slo_status() -> Dict[str, Any]:
    return {
        "targets": {"edge_uptime_pct": 99.5, "ingest_p95_ms": 250},
        "measured": {"edge_uptime_pct": "o'lchanmagan", "ingest_p95_ms": "o'lchanmagan"},
        "rpo_minutes": 15,
        "rto_minutes": 60,
    }
