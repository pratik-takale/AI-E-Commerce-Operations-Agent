from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # App
    APP_NAME: str = "AI E-Commerce Agent"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: str = "development"

    # Database and Redis
    DATABASE_URL: str
    REDIS_URL: str = "redis://localhost:6379/0"

    # Authentication (no default on purpose: the app must not start with a weak key)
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

    # Allowed frontend origins (CORS), separated by commas
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @field_validator("SECRET_KEY")
    @classmethod
    def secret_key_must_be_long(cls, value: str) -> str:
        if len(value) < 32:
            raise ValueError("SECRET_KEY must be at least 32 characters long")
        return value

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",")]


settings = Settings()