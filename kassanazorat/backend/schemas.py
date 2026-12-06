from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID

import pydantic
_IS_V2 = int(pydantic.__version__.split(".")[0]) >= 2


def _pat(p: str) -> dict:
    return {"pattern": p} if _IS_V2 else {"regex": p}


def _list_len(min_i: int, max_i: int) -> dict:
    return {"min_length": min_i, "max_length": max_i} if _IS_V2 else {"min_items": min_i, "max_items": max_i}

from pydantic import BaseModel, Field, validator


class EventType(str, Enum):
    bypass_scan = "bypass_scan"
    queue_long = "queue_long"
    pos_mismatch = "pos_mismatch"
    device_health = "device_health"


class Evidence(BaseModel):
    thumbnail_b64: Optional[str] = None
    blurred: bool = True


class EventMeta(BaseModel):
    fps: float = Field(..., ge=0.0)
    model_version: str = Field(..., min_length=1)
    config_hash: str = Field(..., min_length=1)


class EventIn(BaseModel):
    event_id: UUID
    device_id: str = Field(..., min_length=1)
    store_id: str = Field(..., min_length=1)
    register_id: str = Field(..., min_length=1)
    cashier_id: Optional[str] = None
    shift_id: Optional[str] = None
    type: EventType
    ts_start: str
    ts_end: str
    confidence: float = Field(..., ge=0.0, le=1.0)
    zone_path: List[str] = Field(default_factory=list)
    queue_count: Optional[int] = Field(default=None, ge=0)
    evidence: Optional[Evidence] = None
    meta: EventMeta

    @validator("ts_start", "ts_end")
    def validate_iso8601(cls, v: str) -> str:
        try:
            datetime.fromisoformat(v.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("ts_start va ts_end ISO8601 formatida bo'lishi kerak") from exc
        return v

    @validator("queue_count")
    def validate_queue_count(cls, v: Optional[int], values: dict) -> Optional[int]:
        if values.get("type") == EventType.queue_long and (v is None or v < 5):
            raise ValueError("queue_long hodisasi uchun queue_count >= 5 bo'lishi shart")
        return v


class EventBatchIn(BaseModel):
    events: List[EventIn] = Field(..., **_list_len(1, 200))


class EventIngestResponse(BaseModel):
    status: str
    event_id: str
    duplicate: bool = False
    pos_mismatch_created: bool = False


class EventReviewIn(BaseModel):
    verdict: str = Field(..., **_pat("^(tasdiqlandi|notogri_signal)$"))
    comment: Optional[str] = Field(default=None, max_length=500)
    assigned_to: Optional[str] = Field(default=None, max_length=64)


class BulkReviewIn(BaseModel):
    event_ids: List[str] = Field(..., **_list_len(1, 100))
    verdict: str = Field(..., **_pat("^(tasdiqlandi|notogri_signal)$"))
    comment: Optional[str] = Field(default=None, max_length=500)


class SavedFilterIn(BaseModel):
    name: str = Field(..., min_length=2, max_length=80)
    filters: Dict[str, Any]


class LoginIn(BaseModel):
    email: str = Field(..., min_length=3)
    password: str = Field(..., min_length=4)


class RefreshTokenIn(BaseModel):
    refresh_token: str = Field(..., min_length=10)


class POSReceiptIn(BaseModel):
    receipt_id: str = Field(..., min_length=1)
    store_id: str = Field(..., min_length=1)
    register_id: str = Field(..., min_length=1)
    ts: str
    items_count: int = Field(..., ge=1)
    total_uzs: float = Field(..., ge=0.0)

    @validator("ts")
    def validate_ts(cls, v: str) -> str:
        try:
            datetime.fromisoformat(v.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("ts ISO8601 formatida bo'lishi kerak") from exc
        return v


class OrgSettingsIn(BaseModel):
    pos_time_window_sec: Optional[int] = Field(default=None, ge=1, le=300)
    pos_amount_tolerance_uzs: Optional[float] = Field(default=None, ge=0.0)
    retention_days: Optional[int] = Field(default=None, ge=1, le=365)
    min_eval_samples: Optional[int] = Field(default=None, ge=1, le=500)


class PilotApplicationIn(BaseModel):
    store_name: str = Field(..., min_length=2, max_length=120)
    business_type: str = Field(..., min_length=2, max_length=60)
    city: str = Field(default="Toshkent", min_length=2, max_length=80)
    registers_count: int = Field(..., ge=1, le=200)
    contact_name: str = Field(..., min_length=2, max_length=100)
    phone: str = Field(..., min_length=7, max_length=30)
    telegram_handle: Optional[str] = Field(default=None, max_length=64)
    notes: Optional[str] = Field(default=None, max_length=500)


class PilotStatusUpdateIn(BaseModel):
    status: str = Field(..., **_pat("^(yangi|aloqada|pilot|rad)$"))


class ROIRequest(BaseModel):
    registers_count: int = Field(default=3, ge=1, le=500)
    daily_receipts_per_register: int = Field(default=180, ge=1, le=5000)
    avg_receipt_uzs: float = Field(default=65000, ge=1000)
    estimated_shrinkage_pct: float = Field(default=1.5, ge=0.1, le=20.0)
    monthly_subscription_per_register_uzs: float = Field(default=350000, ge=0)


class TelegramConfigIn(BaseModel):
    bot_token: Optional[str] = None
    chat_id: Optional[str] = None
    enabled: bool = False
    notify_bypass: bool = True
    notify_queue: bool = True
    notify_pos: bool = True


class AlertRuleIn(BaseModel):
    event_type: EventType
    active_hours: str = Field(default="08:00-23:00")
    quiet_hours: str = Field(default="")
    recipients: str = Field(default="")
    dedup_window_sec: int = Field(default=60, ge=0, le=3600)
    enabled: bool = True


class BillingCheckoutIn(BaseModel):
    plan_code: str = Field(..., **_pat("^(starter|pro|chain)$"))
    billing_cycle: str = Field(default="monthly", **_pat("^(monthly|annual)$"))
    registers_count: int = Field(default=3, ge=1, le=500)
    provider: str = Field(default="payme", **_pat("^(payme|click|uzum)$"))


class SimulateScenarioIn(BaseModel):
    scenario: str = Field(..., **_pat("^(normal_scan|bypass_scan|queue_long|pos_mismatch)$"))
    register_id: str = Field(default="kassa-1", **_pat("^kassa-[1-3]$"))
