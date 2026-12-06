import os
from datetime import timedelta
from pathlib import Path
from urllib.parse import quote_plus

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _csv(name, default):
    return [v.strip() for v in os.environ.get(name, default).split(",") if v.strip()]


def _build_database_uri():
    explicit_url = os.environ.get("DATABASE_URL", "").strip()
    if explicit_url:
        return explicit_url
    host = os.environ.get("DB_HOST", "127.0.0.1").strip()
    port = os.environ.get("DB_PORT", "3306").strip()
    name = os.environ.get("DB_NAME", "padelbook").strip()
    user = quote_plus(os.environ.get("DB_USER", "root").strip())
    password = quote_plus(os.environ.get("DB_PASSWORD", ""))
    auth = f"{user}:{password}" if password else user
    return f"mysql+pymysql://{auth}@{host}:{port}/{name}?charset=utf8mb4"


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-change-me")
    JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "dev-jwt-secret-change-me-at-least-32-chars")
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=int(os.environ.get("JWT_EXPIRES_HOURS", "12")))
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(days=int(os.environ.get("JWT_REFRESH_DAYS", "30")))
    SQLALCHEMY_DATABASE_URI = _build_database_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = (
        {"pool_pre_ping": True, "pool_recycle": 280, "isolation_level": "READ COMMITTED"}
        if not SQLALCHEMY_DATABASE_URI.startswith("sqlite")
        else {}
    )
    JSON_SORT_KEYS = False
    CORS_ORIGINS = _csv(
        "CORS_ORIGINS",
        "http://127.0.0.1:5500,http://localhost:5500,http://127.0.0.1:8000,http://localhost:8000,http://127.0.0.1:3000,http://localhost:3000,http://127.0.0.1:8080,http://localhost:8080,http://127.0.0.1:5173,http://localhost:5173",
    )

    # Règles métier
    TIMEZONE = os.environ.get("APP_TIMEZONE", "Africa/Tunis")
    SLOT_STEP_MINUTES = 30
    ALLOWED_DURATIONS = (60, 90, 120)
    MATCH_DURATION_MINUTES = 90
    MATCH_MAX_PLAYERS = 4
    PASSWORD_MIN_LENGTH = 8

    # Paiement en ligne (laisser "none" tant qu'aucun prestataire réel n'est configuré)
    PAYMENT_PROVIDER = os.environ.get("PAYMENT_PROVIDER", "none").strip().lower()
    PAYMENT_PROVIDER_SECRET = os.environ.get("PAYMENT_PROVIDER_SECRET", "")


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    SQLALCHEMY_ENGINE_OPTIONS = {}
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(minutes=30)
