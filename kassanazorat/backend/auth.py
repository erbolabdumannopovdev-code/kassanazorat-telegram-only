from enum import Enum
from typing import Callable, Dict, Optional

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from backend.database import get_conn
from backend.security import decode_jwt_token

bearer_scheme = HTTPBearer(auto_error=False)


class Role(str, Enum):
    owner = "owner"
    manager = "manager"
    auditor = "auditor"
    viewer = "viewer"
    super_admin = "super-admin"
    partner = "partner"
    cashier = "cashier"


def get_current_user(
    creds: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> Dict[str, str]:
    if not creds or not creds.credentials:
        raise HTTPException(status_code=401, detail="Avtorizatsiya tokeni talab qilinadi")
    payload = decode_jwt_token(creds.credentials, expected_type="access")
    if not payload:
        raise HTTPException(status_code=401, detail="Token yaroqsiz yoki muddati tugagan")
    with get_conn() as conn:
        user = conn.execute(
            "SELECT id, organization_id, email, full_name, role, active FROM users WHERE id = ?",
            (payload["sub"],),
        ).fetchone()
        if not user or not user["active"]:
            raise HTTPException(status_code=401, detail="Foydalanuvchi topilmadi yoki faol emas")
    return {
        "user_id": user["id"],
        "organization_id": user["organization_id"],
        "email": user["email"],
        "full_name": user["full_name"],
        "role": user["role"],
    }


def require_roles(*allowed_roles: Role) -> Callable:
    allowed = {r.value for r in allowed_roles}

    def _checker(user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, str]:
        if user["role"] not in allowed:
            raise HTTPException(
                status_code=403,
                detail=f"Ruxsat yo'q: '{user['role']}' roli bu amalga haqli emas",
            )
        return user

    return _checker
