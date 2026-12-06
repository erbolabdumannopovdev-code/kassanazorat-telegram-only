import os
from dataclasses import dataclass
from typing import Dict, List

from dotenv import load_dotenv

load_dotenv()


def normalize_database_url(url: str, driver: str = "psycopg") -> str:
    """Render beradigan postgres:// yoki postgresql:// URL ni SQLAlchemy drayveriga moslaydi."""
    raw = (url or "").strip()
    if not raw:
        return raw
    if raw.startswith("postgres://"):
        raw = "postgresql://" + raw[len("postgres://"):]
    if raw.startswith("postgresql://"):
        return f"postgresql+{driver}://" + raw[len("postgresql://"):]
    return raw


ALL_FEATURES = [
    "starter",
    "pro",
    "chain",
    "lite",
    "hardware",
    "partner_portal",
    "open_api",
    "bi",
    "pharmacy_mode",
    "admin_panel",
]

PLAN_FEATURES: Dict[str, List[str]] = {
    "lite": ["lite"],
    "starter": ["starter", "lite"],
    "pro": ["starter", "pro", "lite", "bi", "pharmacy_mode"],
    "chain": ALL_FEATURES,
}


@dataclass
class Settings:
    app_env: str = os.environ.get("APP_ENV", "development")
    app_mode: str = os.environ.get("APP_MODE", "demo")
    public_base_url: str = os.environ.get("PUBLIC_BASE_URL", "http://127.0.0.1:8000")
    database_url: str = os.environ.get("DATABASE_URL", "sqlite:///./data/kassanazorat.db")
    jwt_secret_key: str = os.environ.get("JWT_SECRET_KEY", "dev-jwt-secret-change-in-production-32bytes")
    jwt_access_expire_minutes: int = int(os.environ.get("JWT_ACCESS_EXPIRE_MINUTES", "15"))
    jwt_refresh_expire_days: int = int(os.environ.get("JWT_REFRESH_EXPIRE_DAYS", "7"))
    jwt_remember_refresh_days: int = int(os.environ.get("JWT_REMEMBER_REFRESH_DAYS", "30"))
    encryption_key: str = os.environ.get("ENCRYPTION_KEY", "dev-fernet-seed-change-in-production-32b")
    edge_replay_window_seconds: int = int(os.environ.get("EDGE_REPLAY_WINDOW_SECONDS", "300"))
    rate_limit_rpm: int = int(os.environ.get("RATE_LIMIT_REQUESTS_PER_MINUTE", "1000"))
    default_retention_days: int = int(os.environ.get("DEFAULT_RETENTION_DAYS", "30"))
    min_evaluation_samples: int = int(os.environ.get("MIN_EVALUATION_SAMPLES", "20"))
    email_provider: str = os.environ.get("EMAIL_PROVIDER", "console")
    email_api_key: str = os.environ.get("EMAIL_API_KEY", "")
    email_from: str = os.environ.get("EMAIL_FROM", "noreply@kassanazorat.uz")
    telegram_bot_token: str = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    telegram_admin_chat_id: str = os.environ.get("TELEGRAM_ADMIN_CHAT_ID", "")
    render_external_url: str = os.environ.get("RENDER_EXTERNAL_URL", "")
    device_hmac_secret: str = os.environ.get("DEVICE_HMAC_SECRET", "")
    telegram_bot_username: str = os.environ.get("TELEGRAM_BOT_USERNAME", "KassaNazoratBot")
    telegram_login_enabled: bool = os.environ.get("TELEGRAM_LOGIN_ENABLED", "false").lower() == "true"
    turnstile_site_key: str = os.environ.get("TURNSTILE_SITE_KEY", "")
    turnstile_secret_key: str = os.environ.get("TURNSTILE_SECRET_KEY", "")

    @property
    def cors_origins(self) -> List[str]:
        raw = os.environ.get("CORS_ORIGINS", "*")
        return [o.strip() for o in raw.split(",") if o.strip()]

    def is_demo_mode(self) -> bool:
        return os.environ.get("APP_MODE", self.app_mode).lower() == "demo"


    def validate_required_env(self) -> None:
        """Production muhitida majburiy env o'zgaruvchilar borligini tekshiradi (qiymatlarni logga chiqarmasdan)."""
        env = os.environ.get("APP_ENV", self.app_env).lower()
        if env != "production":
            return
        missing = []
        if not os.environ.get("DATABASE_URL", "").strip():
            missing.append("DATABASE_URL")
        if not (os.environ.get("JWT_SECRET", "").strip() or os.environ.get("JWT_SECRET_KEY", "").strip()):
            missing.append("JWT_SECRET")
        if not os.environ.get("DEVICE_HMAC_SECRET", "").strip():
            missing.append("DEVICE_HMAC_SECRET")
        if not os.environ.get("ENCRYPTION_KEY", "").strip():
            missing.append("ENCRYPTION_KEY")
        if missing:
            raise RuntimeError(
                f"XAVFSIZLIK XATOSI: Majburiy environment o'zgaruvchilari topilmadi: {', '.join(missing)}"
            )

    def validate_production_safety(self) -> None:
        env = os.environ.get("APP_ENV", self.app_env).lower()
        mode = os.environ.get("APP_MODE", self.app_mode).lower()
        if env == "production":
            self.validate_required_env()
            if mode == "demo":
                raise RuntimeError(
                    "XAVFSIZLIK XATOSI: APP_ENV=production muhitida APP_MODE=demo bilan ishga tushirish taqiqlanadi!"
                )
            if self.jwt_secret_key.startswith("dev-") or self.encryption_key.startswith("dev-"):
                raise RuntimeError(
                    "XAVFSIZLIK XATOSI: Production muhitida standart dev kalitlardan foydalanish taqiqlanadi!"
                )
            email_key = os.environ.get("EMAIL_API_KEY", self.email_api_key).strip()
            tg_tok = os.environ.get("TELEGRAM_BOT_TOKEN", self.telegram_bot_token).strip()
            if not email_key and not tg_tok:
                raise RuntimeError(
                    "XAVFSIZLIK XATOSI: Production muhitida EMAIL_API_KEY yoki TELEGRAM_BOT_TOKEN dan kamida bittasi sozlanishi shart!"
                )

    def get_feature_flags(self, plan_code: str = "starter") -> Dict[str, bool]:
        if self.is_demo_mode():
            return {feat: True for feat in ALL_FEATURES}
        allowed = set(PLAN_FEATURES.get(plan_code.lower(), ["starter"]))
        return {feat: (feat in allowed) for feat in ALL_FEATURES}


settings = Settings()
