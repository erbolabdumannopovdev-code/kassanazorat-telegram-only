"""Initial 18-table schema for KassaNazorat (PostgreSQL + SQLAlchemy 2).

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-04
"""

from alembic import op
import sqlalchemy as sa

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "organizations",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("plan", sa.String(32), nullable=False, server_default="starter"),
        sa.Column("synthetic", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "stores",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("city", sa.String(80), nullable=False),
        sa.Column("synthetic", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "registers",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("store_id", sa.String(64), sa.ForeignKey("stores.id"), nullable=False),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("synthetic", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.create_table(
        "devices",
        sa.Column("device_id", sa.String(64), primary_key=True),
        sa.Column("store_id", sa.String(64), sa.ForeignKey("stores.id"), nullable=False),
        sa.Column("register_id", sa.String(64), nullable=False),
        sa.Column("device_secret_enc", sa.Text(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("last_seen_ts", sa.String(40)),
        sa.Column("last_fps", sa.Float()),
        sa.Column("model_version", sa.String(64)),
        sa.Column("synthetic", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.create_table(
        "users",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("organization_id", sa.String(64), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("email", sa.String(160), unique=True, nullable=False),
        sa.Column("full_name", sa.String(120), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("synthetic", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "cashiers",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("store_id", sa.String(64), sa.ForeignKey("stores.id"), nullable=False),
        sa.Column("full_name", sa.String(120), nullable=False),
        sa.Column("code", sa.String(32), nullable=False),
        sa.Column("synthetic", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.create_table(
        "shifts",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("register_id", sa.String(64), nullable=False),
        sa.Column("cashier_id", sa.String(64), sa.ForeignKey("cashiers.id")),
        sa.Column("started_at", sa.String(40), nullable=False),
        sa.Column("ended_at", sa.String(40)),
        sa.Column("synthetic", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.create_table(
        "events",
        sa.Column("event_id", sa.String(64), primary_key=True),
        sa.Column("device_id", sa.String(64), nullable=False),
        sa.Column("store_id", sa.String(64), nullable=False),
        sa.Column("register_id", sa.String(64), nullable=False),
        sa.Column("cashier_id", sa.String(64)),
        sa.Column("shift_id", sa.String(64)),
        sa.Column("type", sa.String(32), nullable=False),
        sa.Column("ts_start", sa.String(40), nullable=False),
        sa.Column("ts_end", sa.String(40), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("zone_path_json", sa.Text(), nullable=False),
        sa.Column("queue_count", sa.Integer()),
        sa.Column("meta_json", sa.Text(), nullable=False),
        sa.Column("review_status", sa.String(32), nullable=False, server_default="yangi"),
        sa.Column("verdict", sa.String(32)),
        sa.Column("review_comment", sa.Text()),
        sa.Column("assigned_to", sa.String(64)),
        sa.Column("reviewed_by", sa.String(64)),
        sa.Column("reviewed_at", sa.String(40)),
        sa.Column("synthetic", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.String(40), nullable=False),
    )
    op.create_table(
        "event_evidence",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("event_id", sa.String(64), sa.ForeignKey("events.event_id", ondelete="CASCADE"), unique=True, nullable=False),
        sa.Column("thumbnail_b64", sa.Text()),
        sa.Column("blurred", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.String(40), nullable=False),
    )
    op.create_table(
        "pos_receipts",
        sa.Column("receipt_id", sa.String(64), primary_key=True),
        sa.Column("store_id", sa.String(64), nullable=False),
        sa.Column("register_id", sa.String(64), nullable=False),
        sa.Column("ts", sa.String(40), nullable=False),
        sa.Column("items_count", sa.Integer(), nullable=False),
        sa.Column("total_uzs", sa.Float(), nullable=False),
        sa.Column("adapter_source", sa.String(32), nullable=False, server_default="webhook"),
        sa.Column("synthetic", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.String(40), nullable=False),
    )
    op.create_table(
        "pos_matches",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("event_id", sa.String(64)),
        sa.Column("receipt_id", sa.String(64)),
        sa.Column("store_id", sa.String(64), nullable=False),
        sa.Column("register_id", sa.String(64), nullable=False),
        sa.Column("match_status", sa.String(40), nullable=False),
        sa.Column("amount_diff_uzs", sa.Float(), server_default="0"),
        sa.Column("created_at", sa.String(40), nullable=False),
    )
    op.create_table(
        "alerts",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("event_id", sa.String(64)),
        sa.Column("channel", sa.String(32), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("status", sa.String(40), nullable=False),
        sa.Column("created_at", sa.String(40), nullable=False),
    )
    op.create_table(
        "alert_rules",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("event_type", sa.String(32), nullable=False),
        sa.Column("active_hours", sa.String(32), nullable=False, server_default="00:00-23:59"),
        sa.Column("quiet_hours", sa.String(32), nullable=False, server_default=""),
        sa.Column("recipients", sa.Text(), nullable=False, server_default=""),
        sa.Column("dedup_window_sec", sa.Integer(), nullable=False, server_default="60"),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
    )
    op.create_table(
        "pilot_applications",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("store_name", sa.String(120), nullable=False),
        sa.Column("business_type", sa.String(60), nullable=False),
        sa.Column("city", sa.String(80), nullable=False),
        sa.Column("registers_count", sa.Integer(), nullable=False),
        sa.Column("contact_name", sa.String(100), nullable=False),
        sa.Column("phone", sa.String(30), nullable=False),
        sa.Column("telegram_handle", sa.String(64)),
        sa.Column("notes", sa.Text()),
        sa.Column("status", sa.String(24), nullable=False, server_default="yangi"),
        sa.Column("synthetic", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.String(40), nullable=False),
    )
    op.create_table(
        "audit_log",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("actor_id", sa.String(64), nullable=False),
        sa.Column("actor_role", sa.String(20), nullable=False),
        sa.Column("action", sa.String(64), nullable=False),
        sa.Column("target_type", sa.String(40), nullable=False),
        sa.Column("target_id", sa.String(64), nullable=False),
        sa.Column("details_json", sa.Text()),
        sa.Column("created_at", sa.String(40), nullable=False),
    )
    op.create_table(
        "subscriptions",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("plan_code", sa.String(32), nullable=False),
        sa.Column("billing_cycle", sa.String(16), nullable=False, server_default="monthly"),
        sa.Column("registers_count", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("amount_uzs", sa.Float(), nullable=False),
        sa.Column("provider", sa.String(24), nullable=False, server_default="sandbox"),
        sa.Column("status", sa.String(24), nullable=False, server_default="sandbox_pending"),
        sa.Column("created_at", sa.String(40), nullable=False),
    )
    op.create_table(
        "api_keys",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("organization_id", sa.String(64), nullable=False),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("key_hash", sa.String(128), nullable=False),
        sa.Column("key_enc", sa.Text(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.String(40), nullable=False),
    )
    op.create_table(
        "settings",
        sa.Column("organization_id", sa.String(64), primary_key=True),
        sa.Column("pos_time_window_sec", sa.Integer(), nullable=False, server_default="15"),
        sa.Column("pos_amount_tolerance_uzs", sa.Float(), nullable=False, server_default="1000"),
        sa.Column("retention_days", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("min_eval_samples", sa.Integer(), nullable=False, server_default="20"),
        sa.Column("telegram_bot_token_enc", sa.Text()),
        sa.Column("telegram_chat_id", sa.String(64)),
        sa.Column("telegram_enabled", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("updated_at", sa.String(40), nullable=False),
    )


def downgrade() -> None:
    for table in (
        "settings", "api_keys", "subscriptions", "audit_log", "pilot_applications",
        "alert_rules", "alerts", "pos_matches", "pos_receipts", "event_evidence",
        "events", "shifts", "cashiers", "users", "devices", "registers", "stores", "organizations",
    ):
        op.drop_table(table)
