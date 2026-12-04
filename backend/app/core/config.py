"""Application configuration loaded securely from environment variables."""

from functools import lru_cache
import json
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict
from sqlalchemy.engine import URL

BACKEND_DIR = Path(__file__).resolve().parents[2]
ENV_FILE_PATH = BACKEND_DIR / ".env"

_PLACEHOLDER_VALUES = frozenset(
    {
        "",
        "your_mysql_user",
        "your_mysql_password",
        "change_me",
        "placeholder",
    }
)


class Settings(BaseSettings):
    """Typed runtime settings loaded from ``backend/.env`` and process environment."""

    model_config = SettingsConfigDict(
        env_file=ENV_FILE_PATH,
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True,
    )

    APP_NAME: str = "AI-Powered Personal Finance Intelligence System"
    APP_VERSION: str = "0.1.0"
    APP_ENV: Literal["development", "staging", "production"] = "development"
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"
    API_PREFIX: str = "/api/v1"

    CORS_ORIGINS: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:5173"]
    )

    DB_HOST: str = "127.0.0.1"
    DB_PORT: int = Field(default=3306, ge=1, le=65535)
    DB_NAME: str = "ai_finance_db"
    DB_USER: str = ""
    DB_PASSWORD: SecretStr = Field(default=SecretStr(""))

    DB_POOL_SIZE: int = Field(default=5, ge=1, le=50)
    DB_MAX_OVERFLOW: int = Field(default=10, ge=0, le=100)
    DB_POOL_RECYCLE: int = Field(default=1800, ge=60)
    DB_CONNECT_TIMEOUT: int = Field(default=5, ge=1, le=60)

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def _parse_cors_origins(cls, value: object) -> list[str]:
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        if isinstance(value, str):
            raw = value.strip()
            if not raw:
                return []
            if raw.startswith("["):
                parsed = json.loads(raw)
                if isinstance(parsed, list):
                    return [str(item).strip() for item in parsed if str(item).strip()]
            return [origin.strip() for origin in raw.split(",") if origin.strip()]
        raise ValueError("CORS_ORIGINS must be a comma-separated string or JSON list.")

    @field_validator("LOG_LEVEL", mode="before")
    @classmethod
    def _normalize_log_level(cls, value: object) -> str:
        return str(value).strip().upper() or "INFO"

    def missing_db_settings(self) -> list[str]:
        """Return names of database settings that are unset or still placeholders."""
        missing: list[str] = []
        if self.DB_HOST.strip().lower() in _PLACEHOLDER_VALUES:
            missing.append("DB_HOST")
        if self.DB_NAME.strip().lower() in _PLACEHOLDER_VALUES:
            missing.append("DB_NAME")
        if self.DB_USER.strip().lower() in _PLACEHOLDER_VALUES:
            missing.append("DB_USER")
        if self.DB_PASSWORD.get_secret_value().strip().lower() in _PLACEHOLDER_VALUES:
            missing.append("DB_PASSWORD")
        return missing

    @property
    def is_db_configured(self) -> bool:
        """Whether all required database credentials appear to be configured."""
        return len(self.missing_db_settings()) == 0

    def build_database_url(self) -> URL:
        """Construct a safe SQLAlchemy MySQL+PyMySQL URL without string interpolation."""
        return URL.create(
            drivername="mysql+pymysql",
            username=self.DB_USER,
            password=self.DB_PASSWORD.get_secret_value(),
            host=self.DB_HOST,
            port=self.DB_PORT,
            database=self.DB_NAME,
            query={"charset": "utf8mb4"},
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
