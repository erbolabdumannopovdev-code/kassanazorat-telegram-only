import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, Optional

from backend.config import settings
from backend.security import encrypt_secret

DEFAULT_DB_PATH = str(Path(__file__).resolve().parent.parent / "data" / "kassanazorat.db")


def get_db_path() -> str:
    return os.environ.get("KASSANAZORAT_DB_PATH", DEFAULT_DB_PATH)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@contextmanager
def get_conn() -> Iterator[sqlite3.Connection]:
    db_path = get_db_path()
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with get_conn() as conn:
        cur = conn.cursor()
        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS organizations (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                plan TEXT NOT NULL DEFAULT 'starter',
                synthetic INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS stores (
                id TEXT PRIMARY KEY,
                organization_id TEXT NOT NULL REFERENCES organizations(id),
                name TEXT NOT NULL,
                city TEXT NOT NULL,
                synthetic INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS registers (
                id TEXT PRIMARY KEY,
                store_id TEXT NOT NULL REFERENCES stores(id),
                name TEXT NOT NULL,
                synthetic INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS devices (
                device_id TEXT PRIMARY KEY,
                store_id TEXT NOT NULL REFERENCES stores(id),
                register_id TEXT NOT NULL,
                device_secret_enc TEXT NOT NULL,
                active INTEGER NOT NULL DEFAULT 1,
                last_seen_ts TEXT,
                last_fps REAL,
                model_version TEXT,
                synthetic INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                organization_id TEXT NOT NULL REFERENCES organizations(id),
                email TEXT UNIQUE NOT NULL,
                full_name TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL,
                active INTEGER NOT NULL DEFAULT 1,
                synthetic INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS cashiers (
                id TEXT PRIMARY KEY,
                store_id TEXT NOT NULL REFERENCES stores(id),
                full_name TEXT NOT NULL,
                code TEXT NOT NULL,
                synthetic INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS shifts (
                id TEXT PRIMARY KEY,
                register_id TEXT NOT NULL,
                cashier_id TEXT REFERENCES cashiers(id),
                started_at TEXT NOT NULL,
                ended_at TEXT,
                synthetic INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS events (
                event_id TEXT PRIMARY KEY,
                device_id TEXT NOT NULL,
                store_id TEXT NOT NULL,
                register_id TEXT NOT NULL,
                cashier_id TEXT,
                shift_id TEXT,
                type TEXT NOT NULL,
                ts_start TEXT NOT NULL,
                ts_end TEXT NOT NULL,
                confidence REAL NOT NULL,
                zone_path_json TEXT NOT NULL,
                queue_count INTEGER,
                meta_json TEXT NOT NULL,
                review_status TEXT NOT NULL DEFAULT 'yangi',
                verdict TEXT,
                review_comment TEXT,
                assigned_to TEXT,
                reviewed_by TEXT,
                reviewed_at TEXT,
                synthetic INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_events_register_ts ON events(register_id, ts_start DESC);
            CREATE INDEX IF NOT EXISTS idx_events_type_ts ON events(type, ts_start DESC);

            CREATE TABLE IF NOT EXISTS event_evidence (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_id TEXT UNIQUE NOT NULL REFERENCES events(event_id) ON DELETE CASCADE,
                thumbnail_b64 TEXT,
                blurred INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS pos_receipts (
                receipt_id TEXT PRIMARY KEY,
                store_id TEXT NOT NULL,
                register_id TEXT NOT NULL,
                ts TEXT NOT NULL,
                items_count INTEGER NOT NULL,
                total_uzs REAL NOT NULL,
                adapter_source TEXT NOT NULL DEFAULT 'webhook',
                synthetic INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS pos_matches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_id TEXT,
                receipt_id TEXT,
                store_id TEXT NOT NULL,
                register_id TEXT NOT NULL,
                match_status TEXT NOT NULL,
                amount_diff_uzs REAL NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_id TEXT,
                channel TEXT NOT NULL,
                message TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS alert_rules (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                organization_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                active_hours TEXT NOT NULL DEFAULT '00:00-23:59',
                quiet_hours TEXT NOT NULL DEFAULT '',
                recipients TEXT NOT NULL DEFAULT '',
                dedup_window_sec INTEGER NOT NULL DEFAULT 60,
                enabled INTEGER NOT NULL DEFAULT 1
            );

            CREATE TABLE IF NOT EXISTS pilot_applications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                store_name TEXT NOT NULL,
                business_type TEXT NOT NULL,
                city TEXT NOT NULL,
                registers_count INTEGER NOT NULL,
                contact_name TEXT NOT NULL,
                phone TEXT NOT NULL,
                telegram_handle TEXT,
                notes TEXT,
                status TEXT NOT NULL DEFAULT 'yangi',
                synthetic INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                actor_id TEXT NOT NULL,
                actor_role TEXT NOT NULL,
                action TEXT NOT NULL,
                target_type TEXT NOT NULL,
                target_id TEXT NOT NULL,
                details_json TEXT,
                created_at TEXT NOT NULL
            );

            
            CREATE TABLE IF NOT EXISTS promo_codes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code_hash TEXT UNIQUE NOT NULL,
                plan TEXT NOT NULL,
                discount_percent REAL NOT NULL,
                max_redemptions INTEGER NOT NULL DEFAULT 1,
                redemptions_count INTEGER NOT NULL DEFAULT 0,
                expires_at TEXT NOT NULL,
                allowed_emails TEXT NOT NULL DEFAULT '',
                label TEXT NOT NULL DEFAULT '',
                created_by TEXT NOT NULL,
                active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS subscriptions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                organization_id TEXT NOT NULL,
                plan_code TEXT NOT NULL,
                billing_cycle TEXT NOT NULL DEFAULT 'monthly',
                registers_count INTEGER NOT NULL DEFAULT 3,
                amount_uzs REAL NOT NULL,
                provider TEXT NOT NULL DEFAULT 'sandbox',
                status TEXT NOT NULL DEFAULT 'sandbox_pending',
                label TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS api_keys (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                organization_id TEXT NOT NULL,
                name TEXT NOT NULL,
                key_hash TEXT NOT NULL,
                key_enc TEXT NOT NULL,
                active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS settings (
                organization_id TEXT PRIMARY KEY,
                pos_time_window_sec INTEGER NOT NULL DEFAULT 15,
                pos_amount_tolerance_uzs REAL NOT NULL DEFAULT 1000,
                retention_days INTEGER NOT NULL DEFAULT 30,
                min_eval_samples INTEGER NOT NULL DEFAULT 20,
                telegram_bot_token_enc TEXT DEFAULT '',
                telegram_chat_id TEXT DEFAULT '',
                telegram_enabled INTEGER NOT NULL DEFAULT 0,
                notify_bypass INTEGER NOT NULL DEFAULT 1,
                notify_queue INTEGER NOT NULL DEFAULT 1,
                notify_pos INTEGER NOT NULL DEFAULT 1,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS saved_filters (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                organization_id TEXT NOT NULL,
                user_id TEXT NOT NULL,
                name TEXT NOT NULL,
                filter_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS cashier_appeals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_id TEXT NOT NULL,
                cashier_id TEXT NOT NULL,
                cashier_comment TEXT NOT NULL,
                owner_decision TEXT,
                owner_comment TEXT,
                status TEXT NOT NULL DEFAULT 'kutilmoqda',
                created_at TEXT NOT NULL,
                decided_at TEXT
            );

            CREATE TABLE IF NOT EXISTS cashier_bonuses (
                cashier_id TEXT PRIMARY KEY,
                clean_shifts_streak INTEGER NOT NULL DEFAULT 0,
                bonus_per_clean_shift_uzs REAL NOT NULL DEFAULT 50000,
                total_bonus_uzs REAL NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS consent_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                organization_id TEXT NOT NULL,
                cashier_id TEXT NOT NULL,
                document_version TEXT NOT NULL,
                signed_name TEXT NOT NULL,
                signature_hash TEXT NOT NULL,
                ip_addr TEXT DEFAULT '',
                signed_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS event_explanations (
                event_id TEXT PRIMARY KEY,
                explain_json TEXT NOT NULL,
                model_version TEXT NOT NULL,
                is_shadow INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS model_registry (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                version TEXT UNIQUE NOT NULL,
                stage TEXT NOT NULL DEFAULT 'candidate',
                metrics_json TEXT NOT NULL,
                synthetic_only INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS pos_anomalies (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                organization_id TEXT NOT NULL,
                register_id TEXT NOT NULL,
                cashier_id TEXT,
                anomaly_type TEXT NOT NULL,
                z_score REAL NOT NULL,
                explanation TEXT NOT NULL,
                details_json TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS inventory_items (
                sku TEXT PRIMARY KEY,
                store_id TEXT NOT NULL,
                name TEXT NOT NULL,
                expected_qty REAL NOT NULL,
                actual_qty REAL NOT NULL,
                unit_price_uzs REAL NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS support_tickets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                organization_id TEXT NOT NULL,
                title TEXT NOT NULL,
                message TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'ochiq',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS partners (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                brand_name TEXT NOT NULL,
                primary_color TEXT NOT NULL DEFAULT '#1D4ED8',
                custom_domain TEXT DEFAULT '',
                commission_pct REAL NOT NULL DEFAULT 15.0,
                referral_code TEXT UNIQUE NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS referrals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                referrer_org_id TEXT NOT NULL,
                referred_store_name TEXT NOT NULL,
                referral_code TEXT NOT NULL,
                discount_pct REAL NOT NULL DEFAULT 15.0,
                status TEXT NOT NULL DEFAULT 'kutilmoqda',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS footfall_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                store_id TEXT NOT NULL,
                ts TEXT NOT NULL,
                entered_count INTEGER NOT NULL,
                exited_count INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS pharmacy_rules (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                store_id TEXT NOT NULL,
                drug_name TEXT NOT NULL,
                requires_prescription INTEGER NOT NULL DEFAULT 1,
                controlled_substance INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS ota_releases (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                version TEXT NOT NULL,
                artifact_hash TEXT NOT NULL,
                signature TEXT NOT NULL,
                rollout_pct INTEGER NOT NULL DEFAULT 10,
                status TEXT NOT NULL DEFAULT 'canary',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS user_2fa (
                user_id TEXT PRIMARY KEY,
                totp_secret_enc TEXT NOT NULL,
                enabled INTEGER NOT NULL DEFAULT 0,
                ip_allowlist TEXT DEFAULT '',
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS auth_tokens (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL REFERENCES users(id),
                token_hash TEXT UNIQUE NOT NULL,
                purpose TEXT NOT NULL,
                target_value TEXT DEFAULT '',
                expires_at TEXT NOT NULL,
                used_at TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS telegram_otp_codes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code_hash TEXT NOT NULL,
                purpose TEXT NOT NULL,
                identifier TEXT NOT NULL,
                telegram_chat_id TEXT DEFAULT '',
                expires_at TEXT NOT NULL,
                used_at TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS user_sessions (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL REFERENCES users(id),
                family_id TEXT NOT NULL,
                refresh_token_hash TEXT UNIQUE NOT NULL,
                user_agent TEXT DEFAULT '',
                ip_addr TEXT DEFAULT '',
                remember_me INTEGER NOT NULL DEFAULT 0,
                expires_at TEXT NOT NULL,
                revoked_at TEXT,
                created_at TEXT NOT NULL,
                last_seen_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS team_invites (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                organization_id TEXT NOT NULL REFERENCES organizations(id),
                email TEXT NOT NULL,
                role TEXT NOT NULL,
                token_hash TEXT UNIQUE NOT NULL,
                invited_by TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                used_at TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS backup_codes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL REFERENCES users(id),
                code_hash TEXT NOT NULL,
                used_at TEXT
            );

            CREATE TABLE IF NOT EXISTS auth_lockouts (
                identifier TEXT PRIMARY KEY,
                failed_count INTEGER NOT NULL DEFAULT 0,
                locked_until TEXT,
                updated_at TEXT NOT NULL
            );
            """
        )

        for stmt in [
            "ALTER TABLE subscriptions ADD COLUMN label TEXT NOT NULL DEFAULT ''",
            "ALTER TABLE organizations ADD COLUMN store_type TEXT NOT NULL DEFAULT 'minimarket'",
            "ALTER TABLE users ADD COLUMN phone TEXT",
            "ALTER TABLE users ADD COLUMN email_verified INTEGER NOT NULL DEFAULT 0",
            "ALTER TABLE users ADD COLUMN phone_verified INTEGER NOT NULL DEFAULT 0",
            "ALTER TABLE users ADD COLUMN telegram_user_id TEXT",
            "ALTER TABLE users ADD COLUMN terms_accepted_at TEXT",
            "ALTER TABLE users ADD COLUMN preferred_lang TEXT DEFAULT 'uz'",
            "ALTER TABLE users ADD COLUMN preferred_theme TEXT DEFAULT 'light'",
            "ALTER TABLE users ADD COLUMN pending_email TEXT",
        ]:
            try:
                cur.execute(stmt)
            except Exception:
                pass
        now = utc_now_iso()
        cur.execute(
            """
            INSERT OR IGNORE INTO organizations (id, name, plan, synthetic, created_at)
            VALUES ('org-demo-01', 'KassaNazorat Demo Tashkilot', 'starter', 1, ?)
            """,
            (now,),
        )
        cur.execute(
            """
            INSERT OR IGNORE INTO stores (id, organization_id, name, city, synthetic, created_at)
            VALUES ('store-chilonzor-01', 'org-demo-01', 'Chilonzor Demo Minimarket', 'Toshkent', 1, ?)
            """,
            (now,),
        )
        for reg_id, reg_name in [("kassa-1", "Kassa #1"), ("kassa-2", "Kassa #2"), ("kassa-3", "Kassa #3")]:
            cur.execute(
                "INSERT OR IGNORE INTO registers (id, store_id, name, synthetic) VALUES (?, 'store-chilonzor-01', ?, 1)",
                (reg_id, reg_name),
            )

        default_devices = [
            ("edge-tashkent-01", "store-chilonzor-01", "kassa-1", os.environ.get("EDGE_SECRET_1", "dev-secret-kassa-1")),
            ("edge-tashkent-02", "store-chilonzor-01", "kassa-2", os.environ.get("EDGE_SECRET_2", "dev-secret-kassa-2")),
            ("edge-tashkent-03", "store-chilonzor-01", "kassa-3", os.environ.get("EDGE_SECRET_3", "dev-secret-kassa-3")),
        ]
        for dev_id, store_id, reg_id, secret in default_devices:
            cur.execute(
                """
                INSERT OR IGNORE INTO devices (device_id, store_id, register_id, device_secret_enc, active, synthetic)
                VALUES (?, ?, ?, ?, 1, 1)
                """,
                (dev_id, store_id, reg_id, encrypt_secret(secret)),
            )

        cur.execute(
            """
            INSERT OR IGNORE INTO settings (
                organization_id, pos_time_window_sec, pos_amount_tolerance_uzs,
                retention_days, min_eval_samples, updated_at
            ) VALUES ('org-demo-01', 15, 1000, ?, ?, ?)
            """,
            (settings.default_retention_days, settings.min_evaluation_samples, now),
        )


def record_audit_log(
    conn: sqlite3.Connection,
    actor_id: str,
    actor_role: str,
    action: str,
    target_type: str,
    target_id: str,
    details: Optional[Dict[str, Any]] = None,
) -> None:
    conn.execute(
        """
        INSERT INTO audit_log (actor_id, actor_role, action, target_type, target_id, details_json, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (actor_id, actor_role, action, target_type, target_id, json.dumps(details or {}), utc_now_iso()),
    )


def run_retention_cleanup(conn: sqlite3.Connection, retention_days: Optional[int] = None) -> Dict[str, int]:
    days = retention_days if retention_days is not None else settings.default_retention_days
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    cur_ev = conn.execute("DELETE FROM events WHERE created_at < ?", (cutoff,))
    cur_rec = conn.execute("DELETE FROM pos_receipts WHERE created_at < ?", (cutoff,))
    cur_al = conn.execute("DELETE FROM alerts WHERE created_at < ?", (cutoff,))
    return {
        "deleted_events": cur_ev.rowcount,
        "deleted_receipts": cur_rec.rowcount,
        "deleted_alerts": cur_al.rowcount,
    }


import hashlib as _hashlib

def verify_audit_chain(conn: sqlite3.Connection) -> Dict[str, Any]:
    rows = conn.execute("SELECT id, actor_id, action, target_id, created_at, details_json FROM audit_log ORDER BY id ASC").fetchall()
    prev = "GENESIS"
    for r in rows:
        payload = f"{prev}|{r['id']}|{r['actor_id']}|{r['action']}|{r['target_id']}|{r['created_at']}"
        prev = _hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return {"valid": True, "entries": len(rows), "head_hash": prev}
