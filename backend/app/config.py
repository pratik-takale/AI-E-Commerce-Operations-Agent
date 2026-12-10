from typing import Literal

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # App
    APP_NAME: str = "AI E-Commerce Agent"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: str = "development"

    # Database and Redis
    DATABASE_URL: str
    REDIS_URL: str = "redis://localhost:6379/0"

    # Authentication
    SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # Redis: sessions, cache, rate limits
    SESSION_TTL_SECONDS: int = 1800
    SESSION_MAX_MESSAGES: int = 20
    PRODUCT_CACHE_TTL_SECONDS: int = 60
    AUTH_RATE_LIMIT_PER_MINUTE: int = 5
    CHAT_RATE_LIMIT_PER_MINUTE: int = 20

    # Orchestrator
    AGENT_TIMEOUT_SECONDS: int = 15
    PENDING_ACTION_TTL_SECONDS: int = 300
    MAX_PLAN_STEPS: int = 3
    MAX_CHAT_ORDER_QUANTITY: int = 10

    # RAG: embeddings
    RAG_ENABLED: bool = True
    EMBEDDING_PROVIDER: Literal["local", "openai"] = "local"
    EMBEDDING_MODEL: str = "BAAI/bge-small-en-v1.5"
    EMBEDDING_CACHE_DIR: str = ".cache/fastembed"
    OPENAI_API_KEY: str | None = None
    OPENAI_EMBEDDING_MODEL: str = "text-embedding-3-small"

    # RAG: answer generation
    ANTHROPIC_API_KEY: str | None = None

    # Groq LLM
    GROQ_API_KEY: str | None = None
    GROQ_MODEL: str = "openai/gpt-oss-120b"
    LLM_MODEL: str = "claude-haiku-5-5"
    LLM_TIMEOUT_SECONDS: int = 8

    # Product semantic search
    PRODUCT_SEMANTIC_ENABLED: bool = True
    PRODUCT_SEMANTIC_MIN_SIMILARITY: float = 0.5

    # RAG: retrieval and chunking
    RAG_TOP_K: int = 4
    RAG_MIN_SIMILARITY: float = 0.5
    RAG_CHUNK_CHARS: int = 800
    RAG_CHUNK_OVERLAP: int = 120

    # RAG: upload limits
    MAX_UPLOAD_BYTES: int = 5 * 1024 * 1024
    MAX_PDF_PAGES: int = 100
    MAX_CHUNKS_PER_DOCUMENT: int = 400

    # Admin image uploads
    UPLOAD_DIR: str = "uploads"
    MAX_IMAGE_BYTES: int = 2 * 1024 * 1024

    # Conversation memory and limits
    CONTEXT_MAX_MESSAGES: int = 10
    CONTEXT_MAX_TOKENS: int = 1500
    CONTEXT_MAX_MESSAGE_CHARS: int = 600
    MAX_MESSAGES_PER_CONVERSATION: int = 200
    MAX_CONVERSATIONS_PER_USER: int = 50

    # Monitoring
    AGENT_LOG_RETENTION_DAYS: int = 30

    # Uploaded images: local or S3-compatible storage
    STORAGE_BACKEND: Literal["local", "s3"] = "local"
    S3_BUCKET: str | None = None
    S3_ENDPOINT_URL: str | None = None
    S3_REGION: str = "auto"
    S3_ACCESS_KEY_ID: str | None = None
    S3_SECRET_ACCESS_KEY: str | None = None
    S3_PUBLIC_BASE_URL: str | None = None
    # ---------- Payment Gateway ----------
    RAZORPAY_ENABLED: bool = False
    RAZORPAY_KEY_ID: str | None = None
    RAZORPAY_KEY_SECRET: str | None = None
    RAZORPAY_WEBHOOK_SECRET: str | None = None
    PAYMENT_RESERVATION_TTL_SECONDS: int = 900
    # Allowed frontend origins (CORS)
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000"

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore"
    )

    @field_validator("SECRET_KEY")
    @classmethod
    def secret_key_must_be_long(cls, value: str) -> str:
        if len(value) < 32:
            raise ValueError(
                "SECRET_KEY must be at least 32 characters long"
            )
        return value

    @field_validator("DATABASE_URL")
    @classmethod
    def use_psycopg2_driver(cls, value: str) -> str:
        """Normalize PostgreSQL URLs for SQLAlchemy."""
        for prefix in ("postgres://", "postgresql://"):
            if value.startswith(prefix):
                return "postgresql+psycopg2://" + value[len(prefix):]
        return value

    @model_validator(mode="after")
    def production_checks(self):
        """Reject development keys and non-HTTPS CORS origins in production."""
        if self.ENVIRONMENT != "production":
            return self

        if self.SECRET_KEY.lower().startswith(("dev", "change", "replace")):
            raise ValueError("SECRET_KEY looks like a development key")

        if any(
            not origin.startswith("https://")
            for origin in self.cors_origins_list
        ):
            raise ValueError(
                "CORS_ORIGINS must contain only https:// origins in production"
            )

        return self

    @property
    def cors_origins_list(self) -> list[str]:
        return [
            origin.strip().rstrip("/")
            for origin in self.CORS_ORIGINS.split(",")
            if origin.strip()
        ]


settings = Settings()

# Changes:
# 1. Removed duplicate field_validator import.
# 2. Added DATABASE_URL validator.
# 3. Added production security validator.
# 4. Updated CORS origins handling.
# 5. Removed duplicate AGENT_TIMEOUT_SECONDS (retained 15).
# 6. Removed duplicate LLM_TIMEOUT_SECONDS (retained 8).
# 7. Corrected formatting and indentation.
# Existing effective configuration values are preserved.
# Requires psycopg2 driver for normalized PostgreSQL URLs.
# Local execution and testing are not yet verified.