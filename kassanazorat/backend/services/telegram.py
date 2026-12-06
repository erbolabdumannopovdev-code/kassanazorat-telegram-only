import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any, Dict

from backend.database import record_audit_log, utc_now_iso
from backend.security import decrypt_secret


def _in_hhmm_range(now_hhmm: str, span: str) -> bool:
    if not span or "-" not in span:
        return False
    start, end = span.split("-", 1)
    if start <= end:
        return start <= now_hhmm <= end
    return now_hhmm >= start or now_hhmm <= end


def evaluate_alert_rules_and_log(
    conn: sqlite3.Connection,
    event_id: str,
    event_type: str,
    register_id: str,
    confidence: float,
    queue_count: Any = None,
) -> Dict[str, Any]:
    if event_type == "device_health":
        return {"dispatched": False, "reason": "device_health ignored"}

    cfg = conn.execute("SELECT * FROM settings WHERE organization_id = 'org-demo-01'").fetchone()
    now = datetime.now(timezone.utc)
    now_hhmm = now.strftime("%H:%M")

    rule = conn.execute(
        "SELECT * FROM alert_rules WHERE event_type = ? AND enabled = 1 LIMIT 1",
        (event_type,),
    ).fetchone()

    if rule:
        if rule["quiet_hours"] and _in_hhmm_range(now_hhmm, rule["quiet_hours"]):
            return {"dispatched": False, "reason": "tinch_soatlar"}
        if rule["active_hours"] and not _in_hhmm_range(now_hhmm, rule["active_hours"]):
            return {"dispatched": False, "reason": "faol_soatdan_tashqari"}
        cutoff = (now - timedelta(seconds=int(rule["dedup_window_sec"]))).strftime("%Y-%m-%dT%H:%M:%SZ")
        recent = conn.execute(
            "SELECT COUNT(*) FROM alerts WHERE status != 'demo_suppressed' AND message LIKE ? AND created_at >= ?",
            (f"%{register_id}%{event_type}%", cutoff),
        ).fetchone()[0]
        if recent > 0:
            return {"dispatched": False, "reason": "takror_jamlandi"}

    if event_type == "bypass_scan":
        msg = f"[KassaNazorat] {register_id} ({event_type}): ishonch={confidence:.2f}"
    elif event_type == "queue_long":
        msg = f"[KassaNazorat] {register_id} ({event_type}): {queue_count} kishi"
    else:
        msg = f"[KassaNazorat] {register_id} ({event_type})"

    token = decrypt_secret(cfg["telegram_bot_token_enc"]) if cfg else ""
    if not token or not (cfg and cfg["telegram_enabled"]):
        status = "demo_rejim"
    else:
        status = "navbatda"

    conn.execute(
        "INSERT INTO alerts (event_id, channel, message, status, created_at) VALUES (?, 'telegram', ?, ?, ?)",
        (event_id, msg, status, utc_now_iso()),
    )
    return {"dispatched": True, "status": status, "message": msg}


def handle_telegram_command(conn: sqlite3.Connection, command_text: str, actor: str = "telegram_bot") -> Dict[str, Any]:
    cmd = command_text.strip()
    if cmd == "/start" or cmd.startswith("/start "):
        import hashlib, secrets
        parts = cmd.split(maxsplit=1)
        ident = parts[1].strip().lower() if len(parts) > 1 else actor
        code = f"{secrets.randbelow(900000) + 100000}"
        code_hash = hashlib.sha256(code.encode("utf-8")).hexdigest()
        expires_at = (datetime.now(timezone.utc) + timedelta(minutes=15)).strftime("%Y-%m-%dT%H:%M:%SZ")
        conn.execute(
            "INSERT INTO telegram_otp_codes (code_hash, purpose, identifier, telegram_chat_id, expires_at, created_at) VALUES (?, 'register', ?, ?, ?, ?)",
            (code_hash, ident, str(actor), expires_at, utc_now_iso()),
        )
        return {
            "command": "/start",
            "reply": f"KassaNazorat bir martalik tasdiqlash kodingiz: {code}\nSaytga kiriting (15 daqiqa amal qiladi).",
        }
    if cmd == "/today":
        today_prefix = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        cnt = conn.execute("SELECT COUNT(*) FROM events WHERE ts_end LIKE ?", (f"{today_prefix}%",)).fetchone()[0]
        return {"command": "/today", "reply": f"Bugungi hodisalar soni: {cnt}"}

    if cmd == "/top":
        rows = conn.execute(
            "SELECT register_id, COUNT(*) AS cnt FROM events GROUP BY register_id ORDER BY cnt DESC LIMIT 3"
        ).fetchall()
        lines = [f"{r['register_id']}: {r['cnt']}" for r in rows]
        return {"command": "/top", "reply": "Eng ko'p hodisali kassalar: " + (", ".join(lines) or "yo'q")}

    if cmd == "/last":
        row = conn.execute("SELECT event_id, register_id, type, ts_end FROM events ORDER BY created_at DESC LIMIT 1").fetchone()
        if not row:
            return {"command": "/last", "reply": "Hodisalar topilmadi"}
        return {
            "command": "/last",
            "reply": f"Oxirgi: {row['register_id']} | {row['type']} | {row['ts_end']}",
            "inline_keyboard": [
                {"text": "Tasdiqlash", "callback_data": f"confirm:{row['event_id']}"},
                {"text": "Noto'g'ri signal", "callback_data": f"false:{row['event_id']}"},
            ],
        }

    if cmd.startswith("confirm:") or cmd.startswith("false:"):
        action, ev_id = cmd.split(":", 1)
        verdict = "tasdiqlandi" if action == "confirm" else "notogri_signal"
        conn.execute(
            """
            UPDATE events
            SET review_status = 'tekshirildi', verdict = ?, reviewed_by = ?, reviewed_at = ?
            WHERE event_id = ?
            """,
            (verdict, actor, utc_now_iso(), ev_id),
        )
        record_audit_log(conn, actor, "owner", "telegram_review", "event", ev_id, {"verdict": verdict})
        return {"command": "callback", "event_id": ev_id, "verdict": verdict}

    return {"command": "unknown", "reply": "Mavjud buyruqlar: /today, /top, /last"}


def setup_telegram_webhook(bot_token: str, render_external_url: str, http_post: Any = None) -> Dict[str, Any]:
    """Render bepul tarifida uyqudan uyg'onish uchun Telegram Webhook o'rnatadi (token logga chiqmaydi)."""
    token = (bot_token or "").strip()
    base = (render_external_url or "").strip().rstrip("/")
    if not token or not base:
        return {"configured": False, "mode": "demo_or_skipped", "reason": "TELEGRAM_BOT_TOKEN yoki RENDER_EXTERNAL_URL yo'q"}

    if http_post is None:
        import httpx
        http_post = httpx.post

    webhook_url = f"{base}/api/v2/telegram/webhook"
    api_url = f"https://api.telegram.org/bot{token}/setWebhook"
    try:
        resp = http_post(api_url, json={"url": webhook_url}, timeout=6.0)
        ok = getattr(resp, "status_code", 500) == 200
        return {"configured": ok, "mode": "webhook", "webhook_url": webhook_url, "status_code": getattr(resp, "status_code", None)}
    except Exception:
        return {"configured": False, "mode": "webhook_error"}
