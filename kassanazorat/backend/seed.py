"""Synthetic seed script — all generated records are tagged synthetic=1; passwords are randomly generated."""

import json
import os
import secrets
import uuid
from datetime import datetime, timedelta, timezone

from backend.database import get_conn, init_db, utc_now_iso
from backend.routers.promo_billing import hash_promo_code
from backend.security import hash_password


def seed_all(print_credentials: bool = True) -> dict:
    init_db()
    now = datetime.now(timezone.utc)
    now_iso = utc_now_iso()

    # Use explicit env override only if provided, otherwise generate cryptographically random passwords
    env_pwd = os.environ.get("DEMO_SEED_PASSWORD", "").strip()
    generated_credentials = []

    with get_conn() as conn:
        users = [
            ("usr-owner", "org-demo-01", "owner@kassanazorat.uz", "Demo Egasi", "owner"),
            ("usr-manager", "org-demo-01", "manager@kassanazorat.uz", "Demo Menejer", "manager"),
            ("usr-auditor", "org-demo-01", "auditor@kassanazorat.uz", "Demo Auditor", "auditor"),
            ("usr-viewer", "org-demo-01", "viewer@kassanazorat.uz", "Demo Kuzatuvchi", "viewer"),
            ("usr-superadmin", "org-demo-01", "superadmin@kassanazorat.uz", "Demo Super-Admin", "super-admin"),
            ("usr-partner", "org-demo-01", "partner@kassanazorat.uz", "Demo Partnyor", "partner"),
            ("usr-cashier", "org-demo-01", "cashier@kassanazorat.uz", "Demo Kassir", "cashier"),
        ]
        for uid, org_id, email, name, role in users:
            pwd = env_pwd if env_pwd else secrets.token_urlsafe(12)
            cur = conn.execute(
                """
                INSERT OR IGNORE INTO users (id, organization_id, email, full_name, password_hash, role, active, synthetic, created_at)
                VALUES (?, ?, ?, ?, ?, ?, 1, 1, ?)
                """,
                (uid, org_id, email, name, hash_password(pwd), role, now_iso),
            )
            if cur.rowcount > 0:
                generated_credentials.append((email, role, pwd))

        if print_credentials and generated_credentials:
            print("=== SINTETIK DEMO HISOBLAR (bir marta ko'rsatiladi) ===")
            for email, role, pwd in generated_credentials:
                print(f"  {role:12s} | {email:28s} | parol: {pwd}")

        cashiers = [
            ("csh-01", "store-chilonzor-01", "Sintetik Kassir A", "K-01"),
            ("csh-02", "store-chilonzor-01", "Sintetik Kassir B", "K-02"),
        ]
        for cid, sid, cname, code in cashiers:
            conn.execute(
                "INSERT OR IGNORE INTO cashiers (id, store_id, full_name, code, synthetic) VALUES (?, ?, ?, ?, 1)",
                (cid, sid, cname, code),
            )

        conn.execute(
            """
            INSERT OR IGNORE INTO shifts (id, register_id, cashier_id, started_at, synthetic)
            VALUES ('shf-01', 'kassa-1', 'csh-01', ?, 1)
            """,
            ((now - timedelta(hours=4)).strftime("%Y-%m-%dT%H:%M:%SZ"),),
        )

        existing_rule = conn.execute("SELECT COUNT(*) FROM alert_rules").fetchone()[0]
        if existing_rule == 0:
            conn.execute(
                """
                INSERT INTO alert_rules (organization_id, event_type, active_hours, quiet_hours, recipients, dedup_window_sec, enabled)
                VALUES ('org-demo-01', 'bypass_scan', '08:00-23:00', '23:00-08:00', 'owner@kassanazorat.uz', 60, 1)
                """
            )

        existing_ev = conn.execute("SELECT COUNT(*) FROM events WHERE synthetic = 1").fetchone()[0]
        if existing_ev == 0:
            sample_events = [
                ("bypass_scan", "kassa-1", ["red"], None, 0.89),
                ("queue_long", "kassa-2", [], 6, 0.92),
                ("pos_mismatch", "kassa-1", ["green", "red"], None, 0.84),
            ]
            for idx, (etype, reg, zpath, qcnt, conf) in enumerate(sample_events):
                ev_id = str(uuid.uuid4())
                ts_s = (now - timedelta(minutes=15 - idx * 3)).strftime("%Y-%m-%dT%H:%M:%SZ")
                ts_e = (now - timedelta(minutes=15 - idx * 3) + timedelta(seconds=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
                conn.execute(
                    """
                    INSERT INTO events (
                        event_id, device_id, store_id, register_id, cashier_id, shift_id, type,
                        ts_start, ts_end, confidence, zone_path_json, queue_count, meta_json,
                        review_status, synthetic, created_at
                    ) VALUES (?, 'edge-tashkent-01', 'store-chilonzor-01', ?, 'csh-01', 'shf-01', ?, ?, ?, ?, ?, ?, ?, 'yangi', 1, ?)
                    """,
                    (
                        ev_id, reg, etype, ts_s, ts_e, conf,
                        json.dumps(zpath), qcnt,
                        json.dumps({"fps": 15.0, "model_version": "yolo11n+mog2-v1", "config_hash": "seed-01"}),
                        ts_e,
                    ),
                )
                conn.execute(
                    "INSERT INTO event_evidence (event_id, thumbnail_b64, blurred, created_at) VALUES (?, NULL, 1, ?)",
                    (ev_id, ts_e),
                )

        promo_code_env = os.environ.get("PROMO_SEED_CODE", "").strip()
        owner_email_env = os.environ.get("OWNER_EMAIL", "owner@kassanazorat.uz").strip().lower()
        if promo_code_env:
            c_hash = hash_promo_code(promo_code_env)
            expires_90d = (now + timedelta(days=90)).strftime("%Y-%m-%dT%H:%M:%SZ")
            conn.execute(
                """
                INSERT OR IGNORE INTO promo_codes (
                    code_hash, plan, discount_percent, max_redemptions, redemptions_count,
                    expires_at, allowed_emails, label, created_by, active, created_at
                ) VALUES (?, 'chain', 100.0, 1, 0, ?, ?, 'INTERNAL_TEST', 'seed', 1, ?)
                """,
                (c_hash, expires_90d, owner_email_env, now_iso),
            )

    return {"status": "seeded", "synthetic": True, "users_created": len(generated_credentials)}


if __name__ == "__main__":
    print(seed_all(print_credentials=True))
