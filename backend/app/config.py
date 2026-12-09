from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Literal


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
    AGENT_TIMEOUT_SECONDS: int = 10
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
    AGENT_TIMEOUT_SECONDS: int = 15
    LLM_TIMEOUT_SECONDS: int = 8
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
    UPLOAD_DIR: str = "uploads"                 # relative paths are resolved from the backend folder
    MAX_IMAGE_BYTES: int = 2 * 1024 * 1024
    # Conversation memory and limits
    CONTEXT_MAX_MESSAGES: int = 10
    CONTEXT_MAX_TOKENS: int = 1500
    CONTEXT_MAX_MESSAGE_CHARS: int = 600
    MAX_MESSAGES_PER_CONVERSATION: int = 200
    MAX_CONVERSATIONS_PER_USER: int = 50
    # Monitoring
    AGENT_LOG_RETENTION_DAYS: int = 30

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

    @property
    def cors_origins_list(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.CORS_ORIGINS.split(",")
        ]


settings = Settings()