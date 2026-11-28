import base64

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


# ============================================================
# Paths
# ============================================================

# config.py is located at:
# story-service/app/core/config.py
#
# We need the .env located at:
# story-service/.env

CORE_DIR = Path(__file__).resolve().parent
APP_DIR = CORE_DIR.parent
STORY_SERVICE_DIR = APP_DIR.parent

ENV_FILE = STORY_SERVICE_DIR / ".env"


# ============================================================
# Settings
# ============================================================

class Settings(BaseSettings):
    """
    Application configuration for the Cinemor Story Service.
    """

    # ---------------------------------------------------------
    # Application
    # ---------------------------------------------------------

    APP_NAME: str = "Cinemor Story Service"

    APP_VERSION: str = "1.0.0"

    DEBUG: bool = False

    # ---------------------------------------------------------
    # Database
    # ---------------------------------------------------------

    DATABASE_URL: str

    # Connections this server may hold at once (per worker): DB_POOL_SIZE kept open, up to DB_MAX_OVERFLOW more
    # when busy. Keep pool size + overflow (x workers) under your database's connection limit.
    DB_POOL_SIZE: int = 10

    DB_MAX_OVERFLOW: int = 20

    DB_POOL_TIMEOUT: int = 30

    # ---------------------------------------------------------
    # Storage Configuration
    # ---------------------------------------------------------

    # local: Store files on the local filesystem.
    # gcs: Store files in Google Cloud Storage.
    #
    # Local is the default so existing local development
    # continues without requiring GCP credentials.

    STORAGE_BACKEND: Literal["local", "gcs"] = "local"

    # Default local directory:
    # backend/services/story-service/storage

    LOCAL_STORAGE_ROOT: Path = STORY_SERVICE_DIR / "storage"

    # Google Cloud Storage configuration.
    # Required when STORAGE_BACKEND=gcs.

    GCS_BUCKET_NAME: str = "cinemor-media-storage"

    GCS_PROJECT_ID: str = "project-d2ef35c2-6d60-45de-92d"

    # ---------------------------------------------------------
    # OpenRouter
    # ---------------------------------------------------------

    OPENROUTER_API_KEY: str

    OPENROUTER_BASE_URL: str = (
        "https://openrouter.ai/api/v1"
    )

    # ---------------------------------------------------------
    # OpenRouter Video Generation
    # ---------------------------------------------------------

    OPENROUTER_VIDEO_DEFAULT_MODEL: str = "heygen/heygen-video-1"

    OPENROUTER_VIDEO_MODELS: list[str] = [
        "heygen/heygen-video-1",
        "x-ai/grok-imagine-video-1.5-lite",
        "black-forest-labs/flux-video-edit",
        "minimax/hailuo-3-max",
        "alibaba/wan-3.0-prime",
        "kwaivgi/kling-v3.0-std",
    ]

    # One-click generation models.
    ONE_CLICK_VIDEO_MODELS: list[str] = [
        "alibaba/wan-3.0",
        "alibaba/wan-3.0-prime",
        "google/veo-3.1-fast",
        "google/veo-3.1",
        "bytedance/seedance-2.0",
        "bytedance/seedance-2.5",
        "kwaivgi/kling-v3.0-pro",
        "kwaivgi/kling-v3.0-std",
        "minimax/hailuo-3",
        "x-ai/grok-imagine-video-1.5",
        "runway/gen-4.5",
    ]

    # ---------------------------------------------------------
    # Supabase
    # ---------------------------------------------------------

    # Supabase is used for Google OAuth authentication.

    SUPABASE_URL: str

    SUPABASE_ANON_KEY: str

    # ---------------------------------------------------------
    # JWT
    # ---------------------------------------------------------

    JWT_PRIVATE_KEY_B64: str = Field(
        min_length=100,
    )

    JWT_PUBLIC_KEY_B64: str = Field(
        min_length=100,
    )

    JWT_ALGORITHM: str = "RS256"

    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15

    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # ---------------------------------------------------------
    # Authentication Security
    # ---------------------------------------------------------

    MAX_LOGIN_ATTEMPTS: int = 5

    LOGIN_LOCKOUT_MINUTES: int = 15

    # Per visitor IP: FAILED logins allowed in 24 hours (successful logins are never counted, so a whole college
    # or office on one Wi-Fi can sign in). Same default as Auth0's suspicious-IP throttling.
    LOGIN_FAILURES_PER_IP_PER_DAY: int = 100

    # Per visitor IP + email: login attempts per minute (Auth0's default is 20).
    LOGIN_ATTEMPTS_PER_ACCOUNT_IP_PER_MINUTE: int = 20

    # Per visitor IP: sign-ups per minute and per hour (both sign-up routes together).
    SIGNUPS_PER_IP_PER_MINUTE: int = 50

    SIGNUPS_PER_IP_PER_HOUR: int = 300

    # Per email address: emails we send to it (sign-up confirmation, resend, password reset) per hour.
    EMAILS_PER_ADDRESS_PER_HOUR: int = 50

    # A refresh token that was replaced this many seconds ago still works once more (two tabs refreshing at the
    # same moment). Older reuse is treated as theft: every session of the account ends. Supabase uses 10.
    REFRESH_REUSE_GRACE_SECONDS: int = 10

    # ---------------------------------------------------------
    # AI usage per person (stops one account from running up the AI bill)
    # ---------------------------------------------------------

    AI_REQUESTS_PER_MINUTE: int = 20

    AI_REQUESTS_PER_DAY: int = 400

    AI_VIDEO_JOBS_PER_DAY: int = 30

    # ---------------------------------------------------------
    # Refresh Token Cookie
    # ---------------------------------------------------------

    REFRESH_COOKIE_NAME: str = (
        "cinemor_refresh_token"
    )

    REFRESH_COOKIE_SECURE: bool = True

    REFRESH_COOKIE_HTTP_ONLY: bool = True

    REFRESH_COOKIE_SAME_SITE: str = "lax"

    REFRESH_COOKIE_PATH: str = "/api/auth"

    # ---------------------------------------------------------
    # Organization / Email
    # ---------------------------------------------------------

    ORGANIZATION_CODE_LENGTH: int = 12

    # Which service sends email: "smtp" or "resend".

    EMAIL_PROVIDER: str = "smtp"

    EMAIL_FROM: str = "onboarding@resend.dev"

    SMTP_HOST: str = "smtp.gmail.com"

    SMTP_PORT: int = 587

    SMTP_USERNAME: str = ""

    SMTP_PASSWORD: str = ""

    RESEND_API_KEY: str = ""

    RESEND_API_URL: str = "https://api.resend.com/emails"

    EMAIL_VERIFICATION_EXPIRE_HOURS: int = 24

    FRONTEND_URL: str = "http://localhost:5173"

    # ---------------------------------------------------------
    # CORS
    # ---------------------------------------------------------

    CORS_ALLOW_ORIGINS: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:3000,http://127.0.0.1:3000"
    )

    TRUSTED_PROXY_HOPS: int = 0

    CLIENT_IP_HEADER: str = ""

    TESTING_MODE: bool = False

    @property
    def cors_origins(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.CORS_ALLOW_ORIGINS.split(",")
            if origin.strip()
        ]

    # ---------------------------------------------------------
    # Password Security
    # ---------------------------------------------------------

    DUMMY_PASSWORD_HASH: str = Field(
        min_length=50,
    )

    # ---------------------------------------------------------
    # Pydantic Settings
    # ---------------------------------------------------------

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ---------------------------------------------------------
    # Decoded JWT Private Key
    # ---------------------------------------------------------

    @property
    def JWT_PRIVATE_KEY(self) -> str:
        """
        Return the decoded RSA private key in PEM format.
        """

        return base64.b64decode(
            self.JWT_PRIVATE_KEY_B64
        ).decode("utf-8")

    # ---------------------------------------------------------
    # Decoded JWT Public Key
    # ---------------------------------------------------------

    @property
    def JWT_PUBLIC_KEY(self) -> str:
        """
        Return the decoded RSA public key in PEM format.
        """

        return base64.b64decode(
            self.JWT_PUBLIC_KEY_B64
        ).decode("utf-8")


# ============================================================
# Settings Factory
# ============================================================

@lru_cache
def get_settings() -> Settings:
    return Settings()


# ============================================================
# Settings Instance
# ============================================================

settings = get_settings()