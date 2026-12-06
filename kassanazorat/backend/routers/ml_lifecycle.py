import json
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException

from backend.auth import Role, get_current_user, require_roles
from backend.database import get_conn, init_db, record_audit_log, utc_now_iso
from edge.eval.active_learning import retrain_threshold_model

router = APIRouter(prefix="/api/v2", tags=["ML & Explainability"])


@router.get("/events/{event_id}/explain")
def explain_event(event_id: str, user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM event_explanations WHERE event_id = ?", (event_id,)).fetchone()
        if row:
            return {
                "event_id": event_id,
                "model_version": row["model_version"],
                "is_shadow": bool(row["is_shadow"]),
                "explanation": json.loads(row["explain_json"]),
            }
        ev = conn.execute("SELECT type, confidence, zone_path_json FROM events WHERE event_id = ?", (event_id,)).fetchone()
        if not ev:
            raise HTTPException(status_code=404, detail="Hodisa topilmadi")
        return {
            "event_id": event_id,
            "model_version": "yolo11n+flow-v2",
            "is_shadow": False,
            "explanation": {
                "total_confidence": ev["confidence"],
                "factors": [{"signal": ev["type"], "detail": f"Zona: {ev['zone_path_json']}", "delta": ev["confidence"]}],
            },
        }


@router.get("/models")
def list_models(user: Dict[str, str] = Depends(require_roles(Role.owner, Role.manager, Role.auditor))) -> Dict[str, Any]:
    init_db()
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM model_registry ORDER BY id DESC").fetchall()
    return {"items": [dict(r) for r in rows]}


@router.post("/models/retrain")
def trigger_retrain(user: Dict[str, str] = Depends(require_roles(Role.owner))) -> Dict[str, Any]:
    init_db()
    now = utc_now_iso()
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT confidence, verdict FROM events WHERE verdict IN ('tasdiqlandi', 'notogri_signal')"
        ).fetchall()
        samples = [{"confidence": r["confidence"], "verdict": r["verdict"]} for r in rows]
        res = retrain_threshold_model(samples)
        conn.execute(
            """
            INSERT OR REPLACE INTO model_registry (version, stage, metrics_json, synthetic_only, created_at)
            VALUES (?, 'shadow', ?, ?, ?)
            """,
            (res["version"], json.dumps(res), 1 if not samples else 0, now),
        )
        record_audit_log(conn, user["user_id"], user["role"], "model_retrain", "model", res["version"], res)
    return {"stage": "shadow", **res}


@router.post("/models/{version}/promote")
def promote_model(
    version: str,
    stage: str = "canary",
    user: Dict[str, str] = Depends(require_roles(Role.owner)),
) -> Dict[str, Any]:
    if stage not in ("shadow", "canary", "production"):
        raise HTTPException(status_code=400, detail="Bosqich shadow, canary yoki production bo'lishi kerak")
    with get_conn() as conn:
        cur = conn.execute("UPDATE model_registry SET stage = ? WHERE version = ?", (stage, version))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Model versiyasi topilmadi")
        record_audit_log(conn, user["user_id"], user["role"], "model_promote", "model", version, {"stage": stage})
    return {"version": version, "stage": stage}
