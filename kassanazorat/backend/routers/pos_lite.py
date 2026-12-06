import json
from typing import Any, Dict, List

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from backend.auth import Role, get_current_user, require_roles
from backend.schemas import _pat
from backend.database import get_conn, init_db, utc_now_iso
from backend.pos.anomalies import compute_inventory_shrinkage, detect_cashier_pos_anomalies

router = APIRouter(prefix="/api/v2/pos/lite", tags=["POS-Only Lite"])


class POSLogIn(BaseModel):
    register_id: str = Field(default="kassa-1")
    cashier_id: str = Field(..., min_length=1)
    event_type: str = Field(..., **_pat("^(void|refund|discount_abuse|price_override|no_sale_drawer_open|late_edit)$"))
    amount_uzs: float = Field(default=0.0, ge=0.0)


class POSBatchAnalyzeIn(BaseModel):
    metric_label: str = Field(default="bekor qilingan chek")
    cashier_counts: Dict[str, int]


class InventoryItemIn(BaseModel):
    sku: str
    name: str
    expected_qty: float
    actual_qty: float
    unit_price_uzs: float


class InventoryCheckIn(BaseModel):
    store_id: str = Field(default="store-chilonzor-01")
    items: List[InventoryItemIn]


@router.post("/analyze")
def analyze_pos_anomalies(
    body: POSBatchAnalyzeIn,
    user: Dict[str, str] = Depends(require_roles(Role.owner, Role.manager, Role.auditor)),
) -> Dict[str, Any]:
    init_db()
    anomalies = detect_cashier_pos_anomalies(body.cashier_counts, metric_label=body.metric_label)
    now = utc_now_iso()
    with get_conn() as conn:
        for a in anomalies:
            conn.execute(
                """
                INSERT INTO pos_anomalies (organization_id, register_id, cashier_id, anomaly_type, z_score, explanation, details_json, created_at)
                VALUES (?, 'pos-lite', ?, ?, ?, ?, ?, ?)
                """,
                (user["organization_id"], a["cashier_id"], body.metric_label, a["z_score"], a["explanation"], json.dumps(a), now),
            )
    return {"package": "Lite (kamerasiz)", "warning": "signal isbot emas", "anomalies": anomalies}


@router.get("/anomalies")
def list_pos_anomalies(user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, Any]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM pos_anomalies ORDER BY id DESC LIMIT 100").fetchall()
    return {"warning": "signal isbot emas", "items": [dict(r) for r in rows]}


@router.post("/inventory-check")
def check_inventory_shrinkage(
    body: InventoryCheckIn,
    user: Dict[str, str] = Depends(require_roles(Role.owner, Role.manager, Role.auditor)),
) -> Dict[str, Any]:
    init_db()
    now = utc_now_iso()
    raw_items = [it.dict() for it in body.items]
    result = compute_inventory_shrinkage(raw_items)
    with get_conn() as conn:
        for it in raw_items:
            conn.execute(
                """
                INSERT OR REPLACE INTO inventory_items (sku, store_id, name, expected_qty, actual_qty, unit_price_uzs, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (it["sku"], body.store_id, it["name"], it["expected_qty"], it["actual_qty"], it["unit_price_uzs"], now),
            )
    return {"store_id": body.store_id, **result}
