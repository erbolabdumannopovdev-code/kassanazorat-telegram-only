import os
import asyncio
import csv
import io
import json
import time
import uuid
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import openpyxl
from fastapi import Depends, FastAPI, File, Header, HTTPException, Query, Request, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from backend.auth import Role, get_current_user, require_roles
from backend.config import settings
from backend.database import get_conn, init_db, record_audit_log, run_retention_cleanup, utc_now_iso
from backend.pos.adapters import CSVExcelPOSAdapter, MockPOSGenerator
from backend.pos.matcher import EventForMatch, ReceiptForMatch, match_events_with_receipts
from backend.schemas import (
    _pat,
    AlertRuleIn,
    BillingCheckoutIn,
    BulkReviewIn,
    EventIn,
    EventIngestResponse,
    EventReviewIn,
    EventType,
    LoginIn,
    OrgSettingsIn,
    POSReceiptIn,
    PilotApplicationIn,
    PilotStatusUpdateIn,
    ROIRequest,
    RefreshTokenIn,
    SavedFilterIn,
    SimulateScenarioIn,
    TelegramConfigIn,
)
from backend.security import (
    compute_hmac_signature,
    create_jwt_token,
    decode_jwt_token,
    decrypt_secret,
    encrypt_secret,
    sanitize_csv_cell,
    verify_hmac_signature,
    verify_password,
    verify_replay_timestamp,
)
from backend.services.billing import PLANS_UZS, calculate_subscription_amount, create_sandbox_payment_checkout
from backend.services.evaluation import (
    compute_accuracy_metrics,
    compute_cashier_stats,
    compute_pilot_criteria,
    compute_tuning_recommendations,
)
from backend.services.metrics import broadcaster, get_logger, metrics
from backend.services.pdf_reports import generate_invoice_pdf, generate_shift_pdf, generate_summary_pdf
from backend.services.telegram import evaluate_alert_rules_and_log, handle_telegram_command, setup_telegram_webhook

from backend.routers.fairness_legal import router as fairness_router
from backend.routers.ml_lifecycle import router as ml_router
from backend.routers.pos_lite import router as pos_lite_router
from backend.routers.onboarding_enterprise import router as enterprise_router
from backend.routers.bi_admin_growth import router as bi_router
from backend.routers.reliability_security import router as sec_router
from backend.routers.promo_billing import router as promo_router
from backend.routers.pilot_ops import router as pilot_ops_router
from backend.routers.auth_full import router as auth_full_router

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
logger = get_logger("kassanazorat.api")

app = FastAPI(
    title="KassaNazorat API",
    version="2.0.0",
    description="O'zbekistondagi do'kon, minimarket va dorixonalar uchun ishlab chiqarishga yaqin Edge-AI kassa xavfsizligi backend'i",
    openapi_tags=[
        {"name": "Ops", "description": "Health, metrics va tizim holati"},
        {"name": "Auth", "description": "JWT access/refresh va RBAC"},
        {"name": "Ingest", "description": "Edge hodisalarini HMAC + replay himoyasi bilan qabul qilish"},
        {"name": "Events", "description": "Hodisalar jurnali, tekshirish, filtrlar va eksport"},
        {"name": "POS", "description": "POS adapterlar va moslashtirish"},
        {"name": "Evaluation", "description": "Aniqlik, pilot mezoni, tavsiyalar va PDF hisobotlar"},
        {"name": "Telegram", "description": "Telegram bot va ogohlantirish qoidalari"},
        {"name": "Admin", "description": "Pilot arizalari, billing sandbox, sozlamalar va audit"},
    ],
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Simple sliding-window rate limiter per client IP
_rate_buckets: Dict[str, List[float]] = defaultdict(list)


@app.middleware("http")
async def request_context_and_rate_limit(request: Request, call_next):
    req_id = request.headers.get("X-Request-Id", uuid.uuid4().hex[:12])
    path = request.url.path
    if not (path.startswith("/static") or path in ("/", "/health", "/metrics")):
        client_ip = request.client.host if request.client else "unknown"
        now = time.time()
        bucket = [ts for ts in _rate_buckets[client_ip] if now - ts < 60.0]
        if len(bucket) >= settings.rate_limit_rpm:
            metrics.inc("http_rate_limited_total")
            return JSONResponse(
                status_code=429,
                content={"error": {"code": "rate_limited", "message": "So'rovlar limiti oshib ketdi", "details": None}, "request_id": req_id},
            )
        bucket.append(now)
        _rate_buckets[client_ip] = bucket

    metrics.inc("http_requests_total")
    response = await call_next(request)
    response.headers["X-Request-Id"] = req_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(self), microphone=()"
    logger.info(f"{request.method} {request.url.path} -> {response.status_code} [{req_id}]")
    return response


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {"code": f"http_{exc.status_code}", "message": str(exc.detail), "details": None},
            "request_id": request.headers.get("X-Request-Id", ""),
        },
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={
            "error": {"code": "validation_error", "message": "So'rov ma'lumotlari noto'g'ri", "details": exc.errors()},
            "request_id": request.headers.get("X-Request-Id", ""),
        },
    )


app.include_router(fairness_router)
app.include_router(ml_router)
app.include_router(pos_lite_router)
app.include_router(enterprise_router)
app.include_router(bi_router)
app.include_router(sec_router)
app.include_router(promo_router)
app.include_router(pilot_ops_router)
app.include_router(auth_full_router)

@app.on_event("startup")
def on_startup() -> None:
    settings.validate_production_safety()
    init_db()
    if os.environ.get('RENDER_EXTERNAL_URL') and os.environ.get('TELEGRAM_BOT_TOKEN'):
        setup_telegram_webhook(os.environ.get('TELEGRAM_BOT_TOKEN', ''), os.environ.get('RENDER_EXTERNAL_URL', ''))


def _parse_iso(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def _format_event_row(conn: Any, row: Any) -> Dict[str, Any]:
    ev_row = conn.execute(
        "SELECT thumbnail_b64, blurred FROM event_evidence WHERE event_id = ?", (row["event_id"],)
    ).fetchone()
    return {
        "event_id": row["event_id"],
        "device_id": row["device_id"],
        "store_id": row["store_id"],
        "register_id": row["register_id"],
        "cashier_id": row["cashier_id"],
        "shift_id": row["shift_id"],
        "type": row["type"],
        "ts_start": row["ts_start"],
        "ts_end": row["ts_end"],
        "confidence": row["confidence"],
        "zone_path": json.loads(row["zone_path_json"]),
        "queue_count": row["queue_count"],
        "evidence": {"thumbnail_b64": ev_row["thumbnail_b64"], "blurred": bool(ev_row["blurred"])} if ev_row else None,
        "meta": json.loads(row["meta_json"]),
        "review_status": row["review_status"],
        "verdict": row["verdict"],
        "review_comment": row["review_comment"],
        "assigned_to": row["assigned_to"],
        "reviewed_by": row["reviewed_by"],
        "reviewed_at": row["reviewed_at"],
        "synthetic": bool(row["synthetic"]),
        "created_at": row["created_at"],
    }


def _ingest_verified_event(conn: Any, event: EventIn) -> EventIngestResponse:
    existing = conn.execute("SELECT event_id FROM events WHERE event_id = ?", (str(event.event_id),)).fetchone()
    if existing:
        metrics.inc("events_duplicate_total")
        return EventIngestResponse(status="ok", event_id=str(event.event_id), duplicate=True, pos_mismatch_created=False)

    now_iso = utc_now_iso()
    conn.execute(
        """
        INSERT INTO events (
            event_id, device_id, store_id, register_id, cashier_id, shift_id, type,
            ts_start, ts_end, confidence, zone_path_json, queue_count, meta_json,
            review_status, synthetic, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'yangi', 0, ?)
        """,
        (
            str(event.event_id),
            event.device_id,
            event.store_id,
            event.register_id,
            event.cashier_id,
            event.shift_id,
            event.type.value,
            event.ts_start,
            event.ts_end,
            event.confidence,
            json.dumps(event.zone_path),
            event.queue_count,
            json.dumps(event.meta.dict()),
            now_iso,
        ),
    )
    if event.evidence is not None:
        conn.execute(
            "INSERT OR IGNORE INTO event_evidence (event_id, thumbnail_b64, blurred, created_at) VALUES (?, ?, ?, ?)",
            (str(event.event_id), event.evidence.thumbnail_b64, 1 if event.evidence.blurred else 0, now_iso),
        )

    conn.execute(
        "UPDATE devices SET last_seen_ts = ?, last_fps = ?, model_version = ? WHERE device_id = ?",
        (now_iso, event.meta.fps, event.meta.model_version, event.device_id),
    )
    metrics.inc("events_ingested_total")

    evaluate_alert_rules_and_log(
        conn, str(event.event_id), event.type.value, event.register_id, event.confidence, event.queue_count
    )

    pos_mismatch_created = False
    if event.type == EventType.bypass_scan:
        cfg_row = conn.execute("SELECT pos_time_window_sec FROM settings WHERE organization_id = 'org-demo-01'").fetchone()
        win_sec = int(cfg_row["pos_time_window_sec"]) if cfg_row else 15
        ev_time = _parse_iso(event.ts_end)
        receipts = conn.execute(
            "SELECT receipt_id, ts FROM pos_receipts WHERE store_id = ? AND register_id = ? ORDER BY ts DESC LIMIT 20",
            (event.store_id, event.register_id),
        ).fetchall()
        matched = any(abs((ev_time - _parse_iso(r["ts"])).total_seconds()) <= win_sec for r in receipts)
        if not matched:
            mismatch_id = str(uuid.uuid4())
            conn.execute(
                """
                INSERT INTO events (
                    event_id, device_id, store_id, register_id, type, ts_start, ts_end,
                    confidence, zone_path_json, queue_count, meta_json, review_status, synthetic, created_at
                ) VALUES (?, ?, ?, ?, 'pos_mismatch', ?, ?, ?, ?, NULL, ?, 'yangi', 0, ?)
                """,
                (
                    mismatch_id,
                    event.device_id,
                    event.store_id,
                    event.register_id,
                    event.ts_start,
                    event.ts_end,
                    round(min(0.99, event.confidence * 0.95), 2),
                    json.dumps(event.zone_path),
                    json.dumps(event.meta.dict()),
                    now_iso,
                ),
            )
            pos_mismatch_created = True

    broadcaster.publish_sync(
        {
            "event_id": str(event.event_id),
            "register_id": event.register_id,
            "type": event.type.value,
            "ts_end": event.ts_end,
            "confidence": event.confidence,
            "queue_count": event.queue_count,
        }
    )
    return EventIngestResponse(
        status="ok",
        event_id=str(event.event_id),
        duplicate=False,
        pos_mismatch_created=pos_mismatch_created,
    )


def _verify_edge_request(
    conn: Any,
    raw_body: bytes,
    x_device_id: Optional[str],
    x_signature: Optional[str],
    x_timestamp: Optional[str],
    require_timestamp: bool,
) -> None:
    if not x_device_id or not x_signature:
        metrics.inc("auth_failures_total")
        raise HTTPException(status_code=401, detail="X-Device-Id va X-Signature sarlavhalari majburiy")
    if require_timestamp or x_timestamp is not None:
        if not verify_replay_timestamp(x_timestamp):
            metrics.inc("auth_replay_rejected_total")
            raise HTTPException(status_code=401, detail="X-Timestamp yaroqsiz yoki replay oynasidan tashqarida")

    device = conn.execute(
        "SELECT device_id, device_secret_enc, active FROM devices WHERE device_id = ?", (x_device_id,)
    ).fetchone()
    if not device or not device["active"]:
        metrics.inc("auth_failures_total")
        raise HTTPException(status_code=401, detail="Noma'lum yoki faol bo'lmagan qurilma")

    secret = decrypt_secret(device["device_secret_enc"])
    if not verify_hmac_signature(raw_body, x_signature, secret):
        metrics.inc("auth_failures_total")
        raise HTTPException(status_code=401, detail="HMAC-SHA256 imzo noto'g'ri")


# ---------------- OPS & HEALTH ----------------
@app.get("/health", tags=["Ops"])
def health() -> Dict[str, Any]:
    init_db()
    with get_conn() as conn:
        acc = compute_accuracy_metrics(conn)
    return {
        "status": "ok",
        "service": "KassaNazorat",
        "version": "2.0.0",
        "accuracy_status": acc["status"],
        "accuracy_note": "Real do'kon sharoitidagi aniqlik faqat tasdiqlangan hodisalardan hisoblanadi",
        "ts": utc_now_iso(),
    }



@app.get("/api/v2/status", tags=["Ops"])
def public_status_json() -> Dict[str, Any]:
    init_db()
    with get_conn() as conn:
        devs = conn.execute("SELECT device_id, register_id, active, last_seen_ts FROM devices").fetchall()
        cfg = conn.execute("SELECT telegram_enabled FROM settings WHERE organization_id = 'org-demo-01'").fetchone()
    return {
        "api": "ok",
        "app_mode": "demo" if settings.is_demo_mode() else "production",
        "edge_devices": [dict(d) for d in devs],
        "telegram": "yoqilgan" if (cfg and cfg["telegram_enabled"]) else "demo_yoki_ochiq",
        "ts": utc_now_iso(),
    }



@app.get("/register", include_in_schema=False)
@app.get("/login", include_in_schema=False)
@app.get("/verify-email", include_in_schema=False)
@app.get("/forgot-password", include_in_schema=False)
@app.get("/reset-password", include_in_schema=False)
@app.get("/accept-invite", include_in_schema=False)
@app.get("/account", include_in_schema=False)
def serve_auth_pages():
    return FileResponse(WEB_DIR / "auth.html")

@app.get("/status", tags=["Ops"])
def public_status_page():
    st = public_status_json()
    rows_html = "".join(
        f"<tr><td>{d['device_id']}</td><td>{d['register_id']}</td><td>{'Faol' if d['active'] else 'Ochiq'}</td><td>{d['last_seen_ts'] or '-'}</td></tr>"
        for d in st["edge_devices"]
    )
    html = f"""<!DOCTYPE html><html lang="uz"><head><meta charset="utf-8"><title>KassaNazorat Status</title>
    <style>body{{font-family:sans-serif;max-width:760px;margin:40px auto;padding:0 16px;background:#F4F6FA;color:#0F172A}}
    .card{{background:#fff;border:1px solid #E2E8F0;border-radius:12px;padding:20px;margin-bottom:16px}}
    table{{width:100%;border-collapse:collapse}}th,td{{text-align:left;padding:8px;border-bottom:1px solid #E2E8F0}}</style></head>
    <body><h1>KassaNazorat — Tizim Holati (Status)</h1>
    <div class="card"><strong>API:</strong> {st['api'].upper()} | <strong>Rejim:</strong> {st['app_mode']} | <strong>Telegram:</strong> {st['telegram']} | <strong>Vaqt:</strong> {st['ts']}</div>
    <div class="card"><h3>Edge Qurilmalar</h3><table><thead><tr><th>Qurilma</th><th>Kassa</th><th>Holat</th><th>Oxirgi signal</th></tr></thead><tbody>{rows_html}</tbody></table></div>
    </body></html>"""
    from fastapi.responses import HTMLResponse
    return HTMLResponse(content=html)

@app.get("/metrics", tags=["Ops"], response_class=PlainTextResponse)
def prometheus_metrics() -> str:
    return metrics.render_prometheus()


# ---------------- AUTH & RBAC ----------------
@app.post("/api/v2/auth/login", tags=["Auth"])
def login(body: LoginIn) -> Dict[str, Any]:
    init_db()
    with get_conn() as conn:
        user = conn.execute("SELECT * FROM users WHERE email = ?", (body.email,)).fetchone()
        if not user or not user["active"] or not verify_password(body.password, user["password_hash"]):
            metrics.inc("auth_failures_total")
            raise HTTPException(status_code=401, detail="Email yoki parol noto'g'ri")
        access = create_jwt_token(user["id"], user["role"], user["organization_id"], "access")
        refresh = create_jwt_token(user["id"], user["role"], user["organization_id"], "refresh")
        record_audit_log(conn, user["id"], user["role"], "login", "user", user["id"])
    return {
        "access_token": access,
        "refresh_token": refresh,
        "token_type": "bearer",
        "user": {
            "id": user["id"],
            "email": user["email"],
            "full_name": user["full_name"],
            "role": user["role"],
            "organization_id": user["organization_id"],
        },
    }


@app.post("/api/v2/auth/refresh", tags=["Auth"])
def refresh_token(body: RefreshTokenIn) -> Dict[str, Any]:
    payload = decode_jwt_token(body.refresh_token, expected_type="refresh")
    if not payload:
        raise HTTPException(status_code=401, detail="Refresh token yaroqsiz yoki muddati tugagan")
    access = create_jwt_token(payload["sub"], payload["role"], payload["org_id"], "access")
    return {"access_token": access, "token_type": "bearer"}


@app.get("/api/v2/auth/me", tags=["Auth"])
def auth_me(user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, str]:
    return user



@app.get("/api/v2/features", tags=["Auth"])
def get_features(plan_code: str = Query(default="starter")) -> Dict[str, Any]:
    is_demo = settings.is_demo_mode()
    return {
        "app_mode": "demo" if is_demo else "production",
        "demo_banner": "DEMO REJIM: sintetik ma'lumot" if is_demo else None,
        "feature_flags": settings.get_feature_flags(plan_code),
    }


@app.post("/api/v2/auth/demo-login", tags=["Auth"])
def demo_login(role: str = Query(default="owner")) -> Dict[str, Any]:
    if not settings.is_demo_mode():
        raise HTTPException(status_code=403, detail="Demo kirish production rejimida o'chirilgan")
    init_db()
    with get_conn() as conn:
        user = conn.execute("SELECT * FROM users WHERE role = ? AND synthetic = 1 LIMIT 1", (role,)).fetchone()
        if not user:
            raise HTTPException(status_code=404, detail=f"Demo foydalanuvchi topilmadi: {role}")
        access = create_jwt_token(user["id"], user["role"], user["organization_id"], "access")
        refresh = create_jwt_token(user["id"], user["role"], user["organization_id"], "refresh")
        record_audit_log(conn, user["id"], user["role"], "demo_login", "user", user["id"])
    return {
        "access_token": access,
        "refresh_token": refresh,
        "token_type": "bearer",
        "app_mode": "demo",
        "user": {
            "id": user["id"],
            "email": user["email"],
            "full_name": user["full_name"],
            "role": user["role"],
            "organization_id": user["organization_id"],
        },
    }


@app.post("/api/v2/demo/reset", tags=["Admin"])
def reset_demo_data() -> Dict[str, Any]:
    if not settings.is_demo_mode():
        raise HTTPException(status_code=403, detail="Demo reset production rejimida taqiqlangan")
    from backend.seed import seed_all
    with get_conn() as conn:
        conn.execute("DELETE FROM events WHERE synthetic = 1")
        conn.execute("DELETE FROM pos_receipts WHERE synthetic = 1")
    res = seed_all(print_credentials=False)
    return {**res, "status": "reset_ok"}

# ---------------- INGEST (SINGLE + BATCH) ----------------
@app.post("/ingest/events", tags=["Ingest"])
async def ingest_events_v2(
    request: Request,
    x_signature: Optional[str] = Header(default=None, alias="X-Signature"),
    x_device_id: Optional[str] = Header(default=None, alias="X-Device-Id"),
    x_timestamp: Optional[str] = Header(default=None, alias="X-Timestamp"),
) -> Dict[str, Any]:
    init_db()
    raw_body = await request.body()
    with get_conn() as conn:
        _verify_edge_request(conn, raw_body, x_device_id, x_signature, x_timestamp, require_timestamp=True)
        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except Exception as exc:
            raise HTTPException(status_code=400, detail="JSON formati noto'g'ri") from exc

        raw_items = payload["events"] if isinstance(payload, dict) and "events" in payload else (payload if isinstance(payload, list) else [payload])
        results: List[Dict[str, Any]] = []
        for item in raw_items:
            if item.get("device_id") != x_device_id:
                raise HTTPException(status_code=400, detail="device_id X-Device-Id sarlavhasiga mos kelmadi")
            try:
                ev = EventIn(**item)
            except Exception as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc
            results.append(_ingest_verified_event(conn, ev).dict())

    return {"status": "ok", "processed": len(results), "results": results}


@app.post("/api/v1/events", response_model=EventIngestResponse, tags=["Ingest"])
async def ingest_event_v1(
    request: Request,
    x_signature: Optional[str] = Header(default=None, alias="X-Signature"),
    x_device_id: Optional[str] = Header(default=None, alias="X-Device-Id"),
    x_timestamp: Optional[str] = Header(default=None, alias="X-Timestamp"),
) -> EventIngestResponse:
    init_db()
    raw_body = await request.body()
    with get_conn() as conn:
        _verify_edge_request(conn, raw_body, x_device_id, x_signature, x_timestamp, require_timestamp=False)
        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except Exception as exc:
            raise HTTPException(status_code=400, detail="JSON formati noto'g'ri") from exc
        if payload.get("device_id") != x_device_id:
            raise HTTPException(status_code=400, detail="JSON ichidagi device_id X-Device-Id sarlavhasiga mos kelmadi")
        try:
            event = EventIn(**payload)
        except Exception as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return _ingest_verified_event(conn, event)


# ---------------- LIVE STREAM (SSE + WEBSOCKET) ----------------
@app.get("/api/v2/events/stream", tags=["Events"])
async def stream_events_sse(request: Request):
    queue = broadcaster.subscribe()

    async def event_gen():
        try:
            yield "event: connected\ndata: {\"status\": \"ok\"}\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    item = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield f"event: new_event\ndata: {json.dumps(item)}\n\n"
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            broadcaster.unsubscribe(queue)

    return StreamingResponse(event_gen(), media_type="text/event-stream")


@app.websocket("/ws/events")
async def stream_events_ws(websocket: WebSocket):
    await websocket.accept()
    queue = broadcaster.subscribe()
    try:
        await websocket.send_json({"status": "connected"})
        while True:
            item = await queue.get()
            await websocket.send_json(item)
    except WebSocketDisconnect:
        pass
    finally:
        broadcaster.unsubscribe(queue)


# ---------------- EVENTS QUERY, REVIEW, SAVED FILTERS, EXPORT ----------------
@app.get("/api/v1/events", tags=["Events"])
@app.get("/api/v2/events", tags=["Events"])
def list_events(
    register_id: Optional[str] = Query(default=None),
    event_type: Optional[str] = Query(default=None, alias="type"),
    review_status: Optional[str] = Query(default=None),
    verdict: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=500),
    limit: Optional[int] = Query(default=None, ge=1, le=500),
) -> Dict[str, Any]:
    init_db()
    effective_limit = limit if limit is not None else page_size
    offset = (page - 1) * effective_limit
    sql = "SELECT * FROM events WHERE 1=1"
    params: List[Any] = []
    if register_id:
        sql += " AND register_id = ?"
        params.append(register_id)
    if event_type:
        sql += " AND type = ?"
        params.append(event_type)
    if review_status:
        sql += " AND review_status = ?"
        params.append(review_status)
    if verdict:
        sql += " AND verdict = ?"
        params.append(verdict)
    if q:
        sql += " AND (event_id LIKE ? OR register_id LIKE ? OR COALESCE(review_comment, '') LIKE ?)"
        like_q = f"%{q}%"
        params.extend([like_q, like_q, like_q])
    sql += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
    params.extend([effective_limit, offset])

    with get_conn() as conn:
        rows = conn.execute(sql, params).fetchall()
        items = [_format_event_row(conn, r) for r in rows]
    return {"items": items, "count": len(items), "page": page, "page_size": effective_limit}


@app.post("/api/v2/events/{event_id}/review", tags=["Events"])
def review_event(
    event_id: str,
    body: EventReviewIn,
    user: Dict[str, str] = Depends(require_roles(Role.owner, Role.manager, Role.auditor)),
) -> Dict[str, Any]:
    init_db()
    now_iso = utc_now_iso()
    with get_conn() as conn:
        row = conn.execute("SELECT event_id FROM events WHERE event_id = ?", (event_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Hodisa topilmadi")
        conn.execute(
            """
            UPDATE events
            SET review_status = 'tekshirildi', verdict = ?, review_comment = ?,
                assigned_to = COALESCE(?, assigned_to), reviewed_by = ?, reviewed_at = ?
            WHERE event_id = ?
            """,
            (body.verdict, body.comment, body.assigned_to, user["user_id"], now_iso, event_id),
        )
        record_audit_log(
            conn,
            user["user_id"],
            user["role"],
            "review_event",
            "event",
            event_id,
            {"verdict": body.verdict, "comment": body.comment, "assigned_to": body.assigned_to},
        )
    return {"status": "tekshirildi", "event_id": event_id, "verdict": body.verdict}


@app.post("/api/v2/events/bulk-review", tags=["Events"])
def bulk_review_events(
    body: BulkReviewIn,
    user: Dict[str, str] = Depends(require_roles(Role.owner, Role.manager, Role.auditor)),
) -> Dict[str, Any]:
    init_db()
    now_iso = utc_now_iso()
    updated = 0
    with get_conn() as conn:
        for ev_id in body.event_ids:
            cur = conn.execute(
                """
                UPDATE events
                SET review_status = 'tekshirildi', verdict = ?, review_comment = ?,
                    reviewed_by = ?, reviewed_at = ?
                WHERE event_id = ?
                """,
                (body.verdict, body.comment, user["user_id"], now_iso, ev_id),
            )
            if cur.rowcount > 0:
                updated += 1
        record_audit_log(
            conn,
            user["user_id"],
            user["role"],
            "bulk_review",
            "event_batch",
            ",".join(body.event_ids[:5]),
            {"updated": updated, "verdict": body.verdict},
        )
    return {"status": "ok", "updated": updated}


@app.get("/api/v2/saved-filters", tags=["Events"])
def list_saved_filters(user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, Any]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT id, name, filter_json, created_at FROM saved_filters WHERE organization_id = ? ORDER BY id DESC",
            (user["organization_id"],),
        ).fetchall()
    return {
        "items": [
            {"id": r["id"], "name": r["name"], "filters": json.loads(r["filter_json"]), "created_at": r["created_at"]}
            for r in rows
        ]
    }


@app.post("/api/v2/saved-filters", tags=["Events"])
def create_saved_filter(body: SavedFilterIn, user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, Any]:
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO saved_filters (organization_id, user_id, name, filter_json, created_at) VALUES (?, ?, ?, ?, ?)",
            (user["organization_id"], user["user_id"], body.name, json.dumps(body.filters), utc_now_iso()),
        )
    return {"id": cur.lastrowid, "name": body.name, "filters": body.filters}


@app.get("/api/v1/events/export", tags=["Events"])
@app.get("/api/v2/events/export", tags=["Events"])
def export_events(
    format: str = Query(default="json", **_pat("^(csv|json|xlsx)$")),
    register_id: Optional[str] = Query(default=None),
):
    init_db()
    sql = "SELECT * FROM events WHERE 1=1"
    params: List[Any] = []
    if register_id:
        sql += " AND register_id = ?"
        params.append(register_id)
    sql += " ORDER BY created_at DESC"

    with get_conn() as conn:
        rows = conn.execute(sql, params).fetchall()
        items = [_format_event_row(conn, r) for r in rows]

    if format == "json":
        return JSONResponse(
            content={"exported_at": utc_now_iso(), "count": len(items), "events": items},
            headers={"Content-Disposition": 'attachment; filename="kassanazorat_events.json"'},
        )

    headers = [
        "event_id", "device_id", "store_id", "register_id", "type",
        "ts_start", "ts_end", "confidence", "zone_path", "queue_count",
        "review_status", "verdict", "review_comment",
    ]

    if format == "xlsx":
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Hodisalar"
        ws.append(headers)
        for it in items:
            ws.append(
                [
                    sanitize_csv_cell(it["event_id"]),
                    sanitize_csv_cell(it["device_id"]),
                    sanitize_csv_cell(it["store_id"]),
                    sanitize_csv_cell(it["register_id"]),
                    sanitize_csv_cell(it["type"]),
                    sanitize_csv_cell(it["ts_start"]),
                    sanitize_csv_cell(it["ts_end"]),
                    it["confidence"],
                    sanitize_csv_cell("->".join(it["zone_path"])),
                    it["queue_count"] if it["queue_count"] is not None else "",
                    sanitize_csv_cell(it["review_status"]),
                    sanitize_csv_cell(it["verdict"]),
                    sanitize_csv_cell(it["review_comment"]),
                ]
            )
        bio = io.BytesIO()
        wb.save(bio)
        return Response(
            content=bio.getvalue(),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": 'attachment; filename="kassanazorat_events.xlsx"'},
        )

    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(headers)
    for it in items:
        writer.writerow(
            [
                sanitize_csv_cell(it["event_id"]),
                sanitize_csv_cell(it["device_id"]),
                sanitize_csv_cell(it["store_id"]),
                sanitize_csv_cell(it["register_id"]),
                sanitize_csv_cell(it["type"]),
                sanitize_csv_cell(it["ts_start"]),
                sanitize_csv_cell(it["ts_end"]),
                it["confidence"],
                sanitize_csv_cell("->".join(it["zone_path"])),
                it["queue_count"] if it["queue_count"] is not None else "",
                sanitize_csv_cell(it["review_status"]),
                sanitize_csv_cell(it["verdict"]),
                sanitize_csv_cell(it["review_comment"]),
            ]
        )
    return PlainTextResponse(
        content=out.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="kassanazorat_events.csv"'},
    )


# ---------------- REGISTERS & SHIFTS (BACKWARD COMPATIBLE) ----------------
@app.get("/api/v1/registers", tags=["Events"])
def get_registers() -> Dict[str, Any]:
    init_db()
    with get_conn() as conn:
        devices = conn.execute("SELECT * FROM devices ORDER BY register_id ASC").fetchall()
        acc = compute_accuracy_metrics(conn)
        registers = []
        for dev in devices:
            reg_id = dev["register_id"]
            latest_ev = conn.execute(
                "SELECT * FROM events WHERE register_id = ? ORDER BY created_at DESC LIMIT 1", (reg_id,)
            ).fetchone()
            bypass_count = conn.execute(
                "SELECT COUNT(*) FROM events WHERE register_id = ? AND type = 'bypass_scan'", (reg_id,)
            ).fetchone()[0]
            q_ev = conn.execute(
                "SELECT queue_count FROM events WHERE register_id = ? AND type = 'queue_long' ORDER BY created_at DESC LIMIT 1",
                (reg_id,),
            ).fetchone()
            pos_mis = conn.execute(
                "SELECT COUNT(*) FROM events WHERE register_id = ? AND type = 'pos_mismatch'", (reg_id,)
            ).fetchone()[0]

            status = "normal"
            if latest_ev:
                if latest_ev["type"] in ("bypass_scan", "pos_mismatch"):
                    status = "alert"
                elif latest_ev["type"] == "queue_long":
                    status = "warning"
            registers.append(
                {
                    "register_id": reg_id,
                    "device_id": dev["device_id"],
                    "store_id": dev["store_id"],
                    "status": status,
                    "last_seen_ts": dev["last_seen_ts"],
                    "last_fps": dev["last_fps"],
                    "model_version": dev["model_version"] or "yolo11n+mog2-v1",
                    "bypass_count": bypass_count,
                    "pos_mismatch_count": pos_mis,
                    "current_queue": q_ev["queue_count"] if q_ev else 0,
                    "latest_event": _format_event_row(conn, latest_ev) if latest_ev else None,
                }
            )
    return {"registers": registers, "accuracy_status": acc["status"]}


@app.get("/api/v1/shifts/rating", tags=["Events"])
def get_shift_ratings() -> Dict[str, Any]:
    init_db()
    with get_conn() as conn:
        devices = conn.execute("SELECT register_id FROM devices ORDER BY register_id ASC").fetchall()
        ratings = []
        for dev in devices:
            reg_id = dev["register_id"]
            bypass = conn.execute("SELECT COUNT(*) FROM events WHERE register_id = ? AND type = 'bypass_scan'", (reg_id,)).fetchone()[0]
            queue_ev = conn.execute("SELECT COUNT(*) FROM events WHERE register_id = ? AND type = 'queue_long'", (reg_id,)).fetchone()[0]
            pos_mis = conn.execute("SELECT COUNT(*) FROM events WHERE register_id = ? AND type = 'pos_mismatch'", (reg_id,)).fetchone()[0]
            score = max(0, 100 - (bypass * 12) - (pos_mis * 10) - (queue_ev * 4))
            grade = "A" if score >= 90 else ("B" if score >= 75 else ("C" if score >= 60 else "D"))
            ratings.append(
                {
                    "register_id": reg_id,
                    "score": score,
                    "grade": grade,
                    "bypass_scan_count": bypass,
                    "queue_long_count": queue_ev,
                    "pos_mismatch_count": pos_mis,
                }
            )
    return {"ratings": ratings}


# ---------------- POS ADAPTERS & RECONCILIATION ----------------
@app.post("/api/v1/pos/receipts", tags=["POS"])
def ingest_pos_receipt(receipt: POSReceiptIn) -> Dict[str, Any]:
    init_db()
    now_iso = utc_now_iso()
    with get_conn() as conn:
        existing = conn.execute("SELECT receipt_id FROM pos_receipts WHERE receipt_id = ?", (receipt.receipt_id,)).fetchone()
        if existing:
            return {"status": "ok", "receipt_id": receipt.receipt_id, "duplicate": True}
        conn.execute(
            """
            INSERT INTO pos_receipts (receipt_id, store_id, register_id, ts, items_count, total_uzs, adapter_source, synthetic, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 'webhook', 0, ?)
            """,
            (receipt.receipt_id, receipt.store_id, receipt.register_id, receipt.ts, receipt.items_count, receipt.total_uzs, now_iso),
        )
    return {"status": "ok", "receipt_id": receipt.receipt_id, "duplicate": False, "audit_status": "qabul_qilindi"}


@app.get("/api/v1/pos/receipts", tags=["POS"])
def list_pos_receipts(limit: int = Query(default=30, ge=1, le=200)) -> Dict[str, Any]:
    init_db()
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM pos_receipts ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
    return {"items": [dict(r) for r in rows], "count": len(rows)}


@app.post("/api/v2/pos/upload", tags=["POS"])
async def upload_pos_file(
    file: UploadFile = File(...),
    user: Dict[str, str] = Depends(require_roles(Role.owner, Role.manager, Role.auditor)),
) -> Dict[str, Any]:
    init_db()
    raw_bytes = await file.read()
    fmt = "xlsx" if (file.filename or "").lower().endswith(".xlsx") else "csv"
    adapter = CSVExcelPOSAdapter()
    records = adapter.parse_payload({"format": fmt, "content": raw_bytes})
    now_iso = utc_now_iso()
    inserted = 0
    with get_conn() as conn:
        for r in records:
            cur = conn.execute(
                """
                INSERT OR IGNORE INTO pos_receipts (receipt_id, store_id, register_id, ts, items_count, total_uzs, adapter_source, synthetic, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?)
                """,
                (r.receipt_id, r.store_id, r.register_id, r.ts, r.items_count, r.total_uzs, r.adapter_source, now_iso),
            )
            inserted += cur.rowcount
        record_audit_log(conn, user["user_id"], user["role"], "pos_upload", "pos_receipts", file.filename or fmt, {"inserted": inserted})
    return {"status": "ok", "parsed": len(records), "inserted": inserted}


@app.post("/api/v2/pos/mock", tags=["POS"])
def generate_mock_pos_receipts(
    count: int = Query(default=3, ge=1, le=50),
    register_id: str = Query(default="kassa-1"),
    user: Dict[str, str] = Depends(require_roles(Role.owner, Role.manager)),
) -> Dict[str, Any]:
    init_db()
    records = MockPOSGenerator().parse_payload({"count": count, "register_id": register_id})
    now_iso = utc_now_iso()
    with get_conn() as conn:
        for r in records:
            conn.execute(
                """
                INSERT OR IGNORE INTO pos_receipts (receipt_id, store_id, register_id, ts, items_count, total_uzs, adapter_source, synthetic, created_at)
                VALUES (?, ?, ?, ?, ?, ?, 'mock', 1, ?)
                """,
                (r.receipt_id, r.store_id, r.register_id, r.ts, r.items_count, r.total_uzs, now_iso),
            )
    return {"status": "ok", "generated": len(records), "synthetic": True}


@app.post("/api/v2/pos/reconcile", tags=["POS"])
def reconcile_pos(user: Dict[str, str] = Depends(require_roles(Role.owner, Role.manager, Role.auditor))) -> Dict[str, Any]:
    init_db()
    with get_conn() as conn:
        cfg = conn.execute("SELECT pos_time_window_sec, pos_amount_tolerance_uzs FROM settings WHERE organization_id = ?", (user["organization_id"],)).fetchone()
        win_sec = int(cfg["pos_time_window_sec"]) if cfg else 15
        tol_uzs = float(cfg["pos_amount_tolerance_uzs"]) if cfg else 1000.0

        ev_rows = conn.execute("SELECT event_id, store_id, register_id, type, ts_end FROM events WHERE type IN ('bypass_scan', 'pos_mismatch')").fetchall()
        rec_rows = conn.execute("SELECT receipt_id, store_id, register_id, ts, total_uzs FROM pos_receipts").fetchall()

        events = [EventForMatch(r["event_id"], r["store_id"], r["register_id"], r["type"], r["ts_end"]) for r in ev_rows]
        receipts = [ReceiptForMatch(r["receipt_id"], r["store_id"], r["register_id"], r["ts"], r["total_uzs"]) for r in rec_rows]

        matches = match_events_with_receipts(events, receipts, time_window_sec=win_sec, amount_tolerance_uzs=tol_uzs)
        conn.execute("DELETE FROM pos_matches")
        now_iso = utc_now_iso()
        for m in matches:
            conn.execute(
                "INSERT INTO pos_matches (event_id, receipt_id, store_id, register_id, match_status, amount_diff_uzs, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (m.event_id, m.receipt_id, m.store_id, m.register_id, m.match_status.value, m.amount_diff_uzs, now_iso),
            )
    return {
        "status": "ok",
        "total_matches": len(matches),
        "summary": {
            "Mos": sum(1 for m in matches if m.match_status.value == "Mos"),
            "Chekda yo'q": sum(1 for m in matches if m.match_status.value == "Chekda yo'q"),
            "Chek bor, video yo'q": sum(1 for m in matches if m.match_status.value == "Chek bor, video yo'q"),
            "Summa farqi": sum(1 for m in matches if m.match_status.value == "Summa farqi"),
        },
    }


@app.get("/api/v2/pos/matches", tags=["POS"])
def list_pos_matches(user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, Any]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM pos_matches ORDER BY id DESC LIMIT 100").fetchall()
    return {"items": [dict(r) for r in rows]}


# ---------------- EVALUATION, RECOMMENDATIONS, CASHIERS & PDF REPORTS ----------------
@app.get("/api/v2/evaluation/accuracy", tags=["Evaluation"])
def get_accuracy(user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, Any]:
    with get_conn() as conn:
        return compute_accuracy_metrics(conn, user["organization_id"])


@app.get("/api/v2/evaluation/pilot-criteria", tags=["Evaluation"])
def get_pilot_criteria(user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, Any]:
    with get_conn() as conn:
        return compute_pilot_criteria(conn, user["organization_id"])


@app.get("/api/v2/evaluation/recommendations", tags=["Evaluation"])
def get_recommendations(user: Dict[str, str] = Depends(require_roles(Role.owner, Role.manager, Role.auditor))) -> Dict[str, Any]:
    with get_conn() as conn:
        return {"recommendations": compute_tuning_recommendations(conn)}


@app.get("/api/v2/cashiers/stats", tags=["Evaluation"])
def get_cashier_stats(user: Dict[str, str] = Depends(require_roles(Role.owner, Role.manager, Role.auditor))) -> Dict[str, Any]:
    with get_conn() as conn:
        return compute_cashier_stats(conn)


@app.get("/api/v2/reports/summary.pdf", tags=["Evaluation"])
def get_summary_pdf(
    period: str = Query(default="weekly", **_pat("^(weekly|monthly)$")),
    user: Dict[str, str] = Depends(require_roles(Role.owner, Role.manager, Role.auditor)),
):
    with get_conn() as conn:
        acc = compute_accuracy_metrics(conn, user["organization_id"])
        rows = conn.execute("SELECT * FROM events ORDER BY created_at DESC LIMIT 50").fetchall()
        events = [_format_event_row(conn, r) for r in rows]
    label = "Haftalik" if period == "weekly" else "Oylik"
    pdf_bytes = generate_summary_pdf(label, acc, events)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="kassanazorat_{period}.pdf"'},
    )


@app.get("/api/v2/reports/shift.pdf", tags=["Evaluation"])
def get_shift_pdf(user: Dict[str, str] = Depends(require_roles(Role.owner, Role.manager, Role.auditor))):
    ratings = get_shift_ratings()["ratings"]
    pdf_bytes = generate_shift_pdf(ratings)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="kassanazorat_shift.pdf"'},
    )


@app.get("/api/v2/reports/invoice.pdf", tags=["Evaluation"])
def get_invoice_pdf(
    plan_code: str = Query(default="starter", **_pat("^(starter|pro|chain)$")),
    billing_cycle: str = Query(default="monthly", **_pat("^(monthly|annual)$")),
    registers_count: int = Query(default=3, ge=1, le=500),
    user: Dict[str, str] = Depends(require_roles(Role.owner)),
):
    calc = calculate_subscription_amount(plan_code, billing_cycle, registers_count)
    pdf_bytes = generate_invoice_pdf(
        "KassaNazorat Demo Tashkilot",
        plan_code,
        billing_cycle,
        registers_count,
        calc["amount_uzs"],
        f"INV-{uuid.uuid4().hex[:6].upper()}",
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="kassanazorat_invoice.pdf"'},
    )


# ---------------- TELEGRAM & ALERT RULES ----------------
@app.get("/api/v1/telegram/config", tags=["Telegram"])
def get_telegram_config() -> Dict[str, Any]:
    init_db()
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM settings WHERE organization_id = 'org-demo-01'").fetchone()
    return {
        "enabled": bool(row["telegram_enabled"]),
        "chat_id": row["telegram_chat_id"],
        "has_bot_token": bool(decrypt_secret(row["telegram_bot_token_enc"] or "")),
        "notify_bypass": bool(row["notify_bypass"]),
        "notify_queue": bool(row["notify_queue"]),
        "notify_pos": bool(row["notify_pos"]),
        "updated_at": row["updated_at"],
    }


@app.post("/api/v1/telegram/config", tags=["Telegram"])
def update_telegram_config(cfg: TelegramConfigIn) -> Dict[str, Any]:
    init_db()
    now_iso = utc_now_iso()
    with get_conn() as conn:
        existing = conn.execute("SELECT telegram_bot_token_enc FROM settings WHERE organization_id = 'org-demo-01'").fetchone()
        token_enc = encrypt_secret(cfg.bot_token) if cfg.bot_token is not None else existing["telegram_bot_token_enc"]
        conn.execute(
            """
            UPDATE settings
            SET telegram_bot_token_enc = ?, telegram_chat_id = ?, telegram_enabled = ?,
                notify_bypass = ?, notify_queue = ?, notify_pos = ?, updated_at = ?
            WHERE organization_id = 'org-demo-01'
            """,
            (
                token_enc,
                cfg.chat_id or "",
                1 if cfg.enabled else 0,
                1 if cfg.notify_bypass else 0,
                1 if cfg.notify_queue else 0,
                1 if cfg.notify_pos else 0,
                now_iso,
            ),
        )
    return {"status": "yangilandi", "updated_at": now_iso}


@app.post("/api/v1/telegram/test", tags=["Telegram"])
def send_telegram_test() -> Dict[str, Any]:
    init_db()
    now_iso = utc_now_iso()
    with get_conn() as conn:
        cfg = conn.execute("SELECT * FROM settings WHERE organization_id = 'org-demo-01'").fetchone()
        msg = "[KassaNazorat] Test xabarnomasi: Telegram integratsiyasi ishlamoqda."
        has_token = bool(decrypt_secret(cfg["telegram_bot_token_enc"] or ""))
        status = "demo_rejim" if not (cfg["telegram_enabled"] and has_token) else "test_navbatda"
        conn.execute(
            "INSERT INTO alerts (event_id, channel, message, status, created_at) VALUES (NULL, 'telegram', ?, ?, ?)",
            (msg, status, now_iso),
        )
    return {"status": status, "message": msg}


@app.get("/api/v1/telegram/logs", tags=["Telegram"])
def get_telegram_logs(limit: int = Query(default=20, ge=1, le=100)) -> Dict[str, Any]:
    init_db()
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM alerts WHERE channel = 'telegram' ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return {"items": [dict(r) for r in rows]}


@app.post("/api/v2/telegram/webhook", tags=["Telegram"])
def telegram_webhook(payload: Dict[str, Any]) -> Dict[str, Any]:
    init_db()
    msg = payload.get("message") or {}
    cb = payload.get("callback_query") or {}
    chat_id = (msg.get("chat") or {}).get("id") or ((cb.get("message") or {}).get("chat") or {}).get("id")
    text = payload.get("text") or payload.get("callback_data") or msg.get("text") or cb.get("data") or ""
    if not text:
        raise HTTPException(status_code=400, detail="Telegram xabari yoki callback_data bo'sh")
    actor = str(chat_id) if chat_id else "telegram_bot"
    with get_conn() as conn:
        res = handle_telegram_command(conn, text, actor=actor)
    bot_token = os.environ.get("TELEGRAM_BOT_TOKEN", settings.telegram_bot_token).strip()
    if bot_token and chat_id and res.get("reply"):
        try:
            import httpx
            httpx.post(f"https://api.telegram.org/bot{bot_token}/sendMessage", json={"chat_id": chat_id, "text": res["reply"]}, timeout=5.0)
        except Exception:
            pass
    return res


@app.get("/api/v2/alert-rules", tags=["Telegram"])
def list_alert_rules(user: Dict[str, str] = Depends(get_current_user)) -> Dict[str, Any]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM alert_rules WHERE organization_id = ?", (user["organization_id"],)).fetchall()
    return {"items": [dict(r) for r in rows]}


@app.post("/api/v2/alert-rules", tags=["Telegram"])
def create_alert_rule(
    body: AlertRuleIn,
    user: Dict[str, str] = Depends(require_roles(Role.owner, Role.manager)),
) -> Dict[str, Any]:
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO alert_rules (organization_id, event_type, active_hours, quiet_hours, recipients, dedup_window_sec, enabled)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user["organization_id"],
                body.event_type.value,
                body.active_hours,
                body.quiet_hours,
                body.recipients,
                body.dedup_window_sec,
                1 if body.enabled else 0,
            ),
        )
        record_audit_log(conn, user["user_id"], user["role"], "create_alert_rule", "alert_rule", str(cur.lastrowid))
    return {"id": cur.lastrowid, "status": "saqlandi"}


# ---------------- PILOTS, ROI, BILLING, SETTINGS, RETENTION, AUDIT ----------------
@app.post("/api/v1/pilots", tags=["Admin"])
def create_pilot_application(pilot: PilotApplicationIn) -> Dict[str, Any]:
    init_db()
    now_iso = utc_now_iso()
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO pilot_applications (
                store_name, business_type, city, registers_count,
                contact_name, phone, telegram_handle, notes, status, synthetic, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'yangi', 0, ?)
            """,
            (
                pilot.store_name,
                pilot.business_type,
                pilot.city,
                pilot.registers_count,
                pilot.contact_name,
                pilot.phone,
                pilot.telegram_handle,
                pilot.notes,
                now_iso,
            ),
        )
        pilot_id = cur.lastrowid
        conn.execute(
            "INSERT INTO alerts (event_id, channel, message, status, created_at) VALUES (NULL, 'telegram', ?, 'demo_rejim', ?)",
            (f"[Pilot Ariza #{pilot_id}] {pilot.store_name} ({pilot.city}, {pilot.registers_count} kassa)", now_iso),
        )
    return {"status": "saqlandi", "id": pilot_id, "store_name": pilot.store_name, "created_at": now_iso}


@app.get("/api/v1/pilots", tags=["Admin"])
def list_pilot_applications_public(limit: int = Query(default=50, ge=1, le=200)) -> Dict[str, Any]:
    init_db()
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM pilot_applications ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return {"items": [dict(r) for r in rows], "count": len(rows)}


@app.get("/api/v2/pilots", tags=["Admin"])
def list_pilot_applications_admin(user: Dict[str, str] = Depends(require_roles(Role.owner, Role.manager))) -> Dict[str, Any]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM pilot_applications ORDER BY id DESC").fetchall()
    return {"items": [dict(r) for r in rows], "count": len(rows)}


@app.patch("/api/v2/pilots/{pilot_id}/status", tags=["Admin"])
def update_pilot_status(
    pilot_id: int,
    body: PilotStatusUpdateIn,
    user: Dict[str, str] = Depends(require_roles(Role.owner, Role.manager)),
) -> Dict[str, Any]:
    with get_conn() as conn:
        cur = conn.execute("UPDATE pilot_applications SET status = ? WHERE id = ?", (body.status, pilot_id))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Pilot arizasi topilmadi")
        record_audit_log(conn, user["user_id"], user["role"], "update_pilot_status", "pilot", str(pilot_id), {"status": body.status})
    return {"id": pilot_id, "status": body.status}


@app.post("/api/v1/roi", tags=["Evaluation"])
def calculate_roi(req: ROIRequest) -> Dict[str, Any]:
    daily_turnover = req.registers_count * req.daily_receipts_per_register * req.avg_receipt_uzs
    monthly_turnover = daily_turnover * 30
    estimated_monthly_loss = monthly_turnover * (req.estimated_shrinkage_pct / 100.0)
    monthly_cost = req.registers_count * req.monthly_subscription_per_register_uzs
    projected_net_if_half_prevented = (estimated_monthly_loss * 0.5) - monthly_cost
    payback_days = round((monthly_cost / (estimated_monthly_loss * 0.5 / 30.0)), 1) if estimated_monthly_loss > 0 else None
    return {
        "monthly_turnover_uzs": round(monthly_turnover),
        "estimated_monthly_loss_uzs": round(estimated_monthly_loss),
        "monthly_subscription_cost_uzs": round(monthly_cost),
        "projected_net_50pct_uzs": round(projected_net_if_half_prevented),
        "estimated_payback_days": payback_days,
        "disclaimer": "Hisob-kitob taxminiy modelga asoslangan; real do'kondagi qaytim darajasi hali o'lchanmagan.",
    }


@app.get("/api/v2/billing/plans", tags=["Admin"])
def get_billing_plans() -> Dict[str, Any]:
    return {"plans": PLANS_UZS, "annual_discount": "2 oy bepul", "mode": "sandbox"}


@app.post("/api/v2/billing/checkout", tags=["Admin"])
def billing_checkout(
    body: BillingCheckoutIn,
    user: Dict[str, str] = Depends(require_roles(Role.owner)),
) -> Dict[str, Any]:
    calc = calculate_subscription_amount(body.plan_code, body.billing_cycle, body.registers_count)
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO subscriptions (organization_id, plan_code, billing_cycle, registers_count, amount_uzs, provider, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 'sandbox_pending', ?)
            """,
            (
                user["organization_id"],
                body.plan_code,
                body.billing_cycle,
                body.registers_count,
                calc["amount_uzs"],
                body.provider,
                utc_now_iso(),
            ),
        )
        sub_id = cur.lastrowid
        record_audit_log(conn, user["user_id"], user["role"], "billing_checkout", "subscription", str(sub_id), calc)
    return create_sandbox_payment_checkout(body.provider, sub_id, calc["amount_uzs"])


@app.get("/api/v2/settings", tags=["Admin"])
def get_org_settings(user: Dict[str, str] = Depends(require_roles(Role.owner, Role.manager))) -> Dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM settings WHERE organization_id = ?", (user["organization_id"],)).fetchone()
    return {
        "organization_id": user["organization_id"],
        "pos_time_window_sec": row["pos_time_window_sec"],
        "pos_amount_tolerance_uzs": row["pos_amount_tolerance_uzs"],
        "retention_days": row["retention_days"],
        "min_eval_samples": row["min_eval_samples"],
        "updated_at": row["updated_at"],
    }


@app.put("/api/v2/settings", tags=["Admin"])
def update_org_settings(body: OrgSettingsIn, user: Dict[str, str] = Depends(require_roles(Role.owner))) -> Dict[str, Any]:
    now_iso = utc_now_iso()
    with get_conn() as conn:
        cur_row = conn.execute("SELECT * FROM settings WHERE organization_id = ?", (user["organization_id"],)).fetchone()
        conn.execute(
            """
            UPDATE settings
            SET pos_time_window_sec = ?, pos_amount_tolerance_uzs = ?,
                retention_days = ?, min_eval_samples = ?, updated_at = ?
            WHERE organization_id = ?
            """,
            (
                body.pos_time_window_sec if body.pos_time_window_sec is not None else cur_row["pos_time_window_sec"],
                body.pos_amount_tolerance_uzs if body.pos_amount_tolerance_uzs is not None else cur_row["pos_amount_tolerance_uzs"],
                body.retention_days if body.retention_days is not None else cur_row["retention_days"],
                body.min_eval_samples if body.min_eval_samples is not None else cur_row["min_eval_samples"],
                now_iso,
                user["organization_id"],
            ),
        )
        record_audit_log(conn, user["user_id"], user["role"], "update_settings", "settings", user["organization_id"], body.dict(exclude_none=True))
    return {"status": "yangilandi", "updated_at": now_iso}


@app.post("/api/v2/retention/run", tags=["Admin"])
def trigger_retention_cleanup(user: Dict[str, str] = Depends(require_roles(Role.owner))) -> Dict[str, Any]:
    with get_conn() as conn:
        cfg = conn.execute("SELECT retention_days FROM settings WHERE organization_id = ?", (user["organization_id"],)).fetchone()
        res = run_retention_cleanup(conn, int(cfg["retention_days"]) if cfg else 30)
        record_audit_log(conn, user["user_id"], user["role"], "retention_cleanup", "organization", user["organization_id"], res)
    return {"status": "ok", **res}


@app.get("/api/v2/organization/export", tags=["Admin"])
def export_org_data(user: Dict[str, str] = Depends(require_roles(Role.owner))) -> Dict[str, Any]:
    with get_conn() as conn:
        events = [dict(r) for r in conn.execute("SELECT * FROM events").fetchall()]
        receipts = [dict(r) for r in conn.execute("SELECT * FROM pos_receipts").fetchall()]
        pilots = [dict(r) for r in conn.execute("SELECT * FROM pilot_applications").fetchall()]
        record_audit_log(conn, user["user_id"], user["role"], "org_export", "organization", user["organization_id"])
    return {"exported_at": utc_now_iso(), "events": events, "pos_receipts": receipts, "pilot_applications": pilots}


@app.delete("/api/v2/organization/data", tags=["Admin"])
def delete_org_data(user: Dict[str, str] = Depends(require_roles(Role.owner))) -> Dict[str, Any]:
    with get_conn() as conn:
        conn.execute("DELETE FROM events")
        conn.execute("DELETE FROM pos_receipts")
        conn.execute("DELETE FROM pos_matches")
        conn.execute("DELETE FROM alerts")
        record_audit_log(conn, user["user_id"], user["role"], "org_data_delete", "organization", user["organization_id"])
    return {"status": "o'chirildi", "ts": utc_now_iso()}


@app.get("/api/v2/audit-log", tags=["Admin"])
def get_audit_log(
    limit: int = Query(default=50, ge=1, le=200),
    user: Dict[str, str] = Depends(require_roles(Role.owner, Role.auditor)),
) -> Dict[str, Any]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return {"items": [dict(r) for r in rows]}


# ---------------- SIMULATOR (BACKWARD COMPATIBLE) ----------------
@app.post("/api/v1/simulator/trigger", tags=["Ingest"])
def trigger_simulator(sim: SimulateScenarioIn) -> Dict[str, Any]:
    init_db()
    reg_num = sim.register_id.split("-")[1]
    device_id = f"edge-tashkent-0{reg_num}"

    with get_conn() as conn:
        dev = conn.execute("SELECT device_secret_enc, store_id FROM devices WHERE device_id = ?", (device_id,)).fetchone()
        if not dev:
            raise HTTPException(status_code=404, detail="Simulyator qurilmasi topilmadi")

        now = datetime.now(timezone.utc)
        ts_start = (now - timedelta(seconds=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
        ts_end = now.strftime("%Y-%m-%dT%H:%M:%SZ")
        ev_id = str(uuid.uuid4())

        if sim.scenario == "normal_scan":
            payload = {
                "event_id": ev_id, "device_id": device_id, "store_id": dev["store_id"], "register_id": sim.register_id,
                "type": "device_health", "ts_start": ts_start, "ts_end": ts_end, "confidence": 0.96,
                "zone_path": ["green", "red"], "queue_count": None, "evidence": {"thumbnail_b64": None, "blurred": True},
                "meta": {"fps": 15.0, "model_version": "yolo11n+mog2-v1", "config_hash": "sim-cfg-01"},
            }
            conn.execute(
                "INSERT INTO pos_receipts (receipt_id, store_id, register_id, ts, items_count, total_uzs, adapter_source, synthetic, created_at) VALUES (?, ?, ?, ?, 2, 34000, 'simulator', 1, ?)",
                (f"sim-chk-{ev_id[:8]}", dev["store_id"], sim.register_id, ts_end, ts_end),
            )
        elif sim.scenario == "bypass_scan":
            payload = {
                "event_id": ev_id, "device_id": device_id, "store_id": dev["store_id"], "register_id": sim.register_id,
                "type": "bypass_scan", "ts_start": ts_start, "ts_end": ts_end, "confidence": 0.89,
                "zone_path": ["red"], "queue_count": None, "evidence": {"thumbnail_b64": None, "blurred": True},
                "meta": {"fps": 15.0, "model_version": "yolo11n+mog2-v1", "config_hash": "sim-cfg-01"},
            }
        elif sim.scenario == "queue_long":
            payload = {
                "event_id": ev_id, "device_id": device_id, "store_id": dev["store_id"], "register_id": sim.register_id,
                "type": "queue_long", "ts_start": ts_start, "ts_end": ts_end, "confidence": 0.91,
                "zone_path": [], "queue_count": 6, "evidence": {"thumbnail_b64": None, "blurred": True},
                "meta": {"fps": 15.0, "model_version": "yolo11n+mog2-v1", "config_hash": "sim-cfg-01"},
            }
        else:
            payload = {
                "event_id": ev_id, "device_id": device_id, "store_id": dev["store_id"], "register_id": sim.register_id,
                "type": "pos_mismatch", "ts_start": ts_start, "ts_end": ts_end, "confidence": 0.85,
                "zone_path": ["green", "red"], "queue_count": None, "evidence": {"thumbnail_b64": None, "blurred": True},
                "meta": {"fps": 15.0, "model_version": "yolo11n+mog2-v1", "config_hash": "sim-cfg-01"},
            }

        secret = decrypt_secret(dev["device_secret_enc"])
        raw_bytes = json.dumps(payload).encode("utf-8")
        sig = compute_hmac_signature(raw_bytes, secret)
        if not verify_hmac_signature(raw_bytes, sig, secret):
            raise HTTPException(status_code=500, detail="Simulyator imzo xatosi")
        res = _ingest_verified_event(conn, EventIn(**payload))
    return {"scenario": sim.scenario, "register_id": sim.register_id, "hmac_verified": True, "result": res.dict()}


if WEB_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")


@app.get("/")
def serve_index():
    index_file = WEB_DIR / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file))
    return {"message": "KassaNazorat API ishlamoqda", "docs": "/docs"}
