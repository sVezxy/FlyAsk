from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    PROJECT_NAME: str = "FlyAsk"
    DATABASE_URL: str = "postgresql+psycopg2://flyask:flyask@localhost:5432/flyask"
    # Optional until auth exists; validated only when set.
    SECRET_KEY: str | None = None
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 48
    PUBLIC_API_URL: str = "http://localhost:8000"
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://localhost:5173"]

    LLM_BASE_URL: str = ""
    LLM_API_KEY: str = ""
    LLM_MODEL: str = "gpt-oss-120b"
    EMBED_MODEL: str = "bge-m3"

    # Daily OpenStreetMap -> services sync (app/service/scheduler.py)
    OSM_SYNC_ENABLED: bool = True
    OSM_SYNC_HOURS: int = 24

    @field_validator("SECRET_KEY")
    @classmethod
    def validate_secret_key(cls, v: str | None) -> str | None:
        if v is None:
            return None
        key = v.strip()
        if len(key) < 32 or key == "change-me-in-env":
            raise ValueError(
                "SECRET_KEY must be set in .env and be at least 32 characters long"
            )
        return key

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )


settings = Settings()
