import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from cryptography.fernet import Fernet

from backend.config import settings

try:
    from argon2 import PasswordHasher as _Argon2Hasher  # type: ignore

    _argon2 = _Argon2Hasher()
except Exception:
    _argon2 = None


def _get_fernet() -> Fernet:
    digest = hashlib.sha256(settings.encryption_key.encode("utf-8")).digest()
    key = base64.urlsafe_b64encode(digest)
    return Fernet(key)


def encrypt_secret(plaintext: str) -> str:
    if not plaintext:
        return ""
    return _get_fernet().encrypt(plaintext.encode("utf-8")).decode("ascii")


def decrypt_secret(ciphertext: str) -> str:
    if not ciphertext:
        return ""
    try:
        return _get_fernet().decrypt(ciphertext.encode("ascii")).decode("utf-8")
    except Exception:
        # Backward compatibility if legacy plaintext was stored
        return ciphertext


def hash_password(password: str) -> str:
    if _argon2 is not None:
        return _argon2.hash(password)
    salt = os.urandom(16)
    dk = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return f"$scrypt${base64.b64encode(salt).decode('ascii')}${base64.b64encode(dk).decode('ascii')}"


def verify_password(password: str, stored_hash: str) -> bool:
    if stored_hash.startswith("$argon2") and _argon2 is not None:
        try:
            return bool(_argon2.verify(stored_hash, password))
        except Exception:
            return False
    if stored_hash.startswith("$scrypt$"):
        try:
            _, _, salt_b64, dk_b64 = stored_hash.split("$")
            salt = base64.b64decode(salt_b64)
            expected_dk = base64.b64decode(dk_b64)
            actual_dk = hashlib.scrypt(
                password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1, dklen=32
            )
            return hmac.compare_digest(actual_dk, expected_dk)
        except Exception:
            return False
    return False


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * ((4 - len(data) % 4) % 4)
    return base64.urlsafe_b64decode(data + padding)


def create_jwt_token(
    subject: str,
    role: str,
    org_id: str,
    token_type: str = "access",
    expires_seconds: Optional[int] = None,
) -> str:
    now = int(time.time())
    if expires_seconds is None:
        if token_type == "refresh":
            expires_seconds = settings.jwt_refresh_expire_days * 86400
        else:
            expires_seconds = settings.jwt_access_expire_minutes * 60
    header = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode("utf-8"))
    payload = _b64url_encode(
        json.dumps(
            {
                "sub": subject,
                "role": role,
                "org_id": org_id,
                "type": token_type,
                "jti": secrets.token_hex(8),
                "iat": now,
                "exp": now + expires_seconds,
            },
            separators=(",", ":"),
        ).encode("utf-8")
    )
    signing_input = f"{header}.{payload}".encode("ascii")
    sig = hmac.new(settings.jwt_secret_key.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header}.{payload}.{_b64url_encode(sig)}"


def decode_jwt_token(token: str, expected_type: str = "access") -> Optional[Dict[str, Any]]:
    try:
        parts = token.split(".")
        if len(parts) != 3:
            return None
        header_b64, payload_b64, sig_b64 = parts
        signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
        expected_sig = hmac.new(
            settings.jwt_secret_key.encode("utf-8"), signing_input, hashlib.sha256
        ).digest()
        if not hmac.compare_digest(_b64url_decode(sig_b64), expected_sig):
            return None
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        if payload.get("type") != expected_type:
            return None
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


def compute_hmac_signature(raw_body: bytes, device_secret: str) -> str:
    return hmac.new(
        key=device_secret.encode("utf-8"),
        msg=raw_body,
        digestmod=hashlib.sha256,
    ).hexdigest()


def verify_hmac_signature(raw_body: bytes, provided_signature: str, device_secret: str) -> bool:
    if not provided_signature or not device_secret:
        return False
    normalized = provided_signature.strip().lower()
    if normalized.startswith("sha256="):
        normalized = normalized[len("sha256="):]
    expected = compute_hmac_signature(raw_body, device_secret)
    return hmac.compare_digest(expected, normalized)


def verify_replay_timestamp(x_timestamp: Optional[str], window_seconds: Optional[int] = None) -> bool:
    """Reject stale edge requests outside the replay protection window."""
    if not x_timestamp:
        return False
    win = window_seconds if window_seconds is not None else settings.edge_replay_window_seconds
    try:
        if x_timestamp.isdigit():
            req_ts = float(x_timestamp)
        else:
            dt = datetime.fromisoformat(x_timestamp.replace("Z", "+00:00"))
            req_ts = dt.timestamp()
        return abs(time.time() - req_ts) <= win
    except Exception:
        return False


def sanitize_csv_cell(value: Any) -> str:
    """Prevent CSV formula injection (=, +, -, @, tab, CR)."""
    if value is None:
        return ""
    text = str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text
