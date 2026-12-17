from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    app_name: str = "TCS Sovereign Microfinance & Treasury Core"
    app_version: str = "2.6.0"
    app_env: str = "development"
    currency_code: str = "GMD"
    secret_key: str = "tcs-sovereign-institutional-vault-secret-key-2026-change-in-prod"
    access_token_expire_minutes: int = 480
    database_url: str = (
        "postgresql+psycopg://tcs_admin:tcs_sovereign_pg@127.0.0.1:5433/tcs_microfinance"
    )
    upload_dir: Path = BASE_DIR / "uploads" / "funding"

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
settings.upload_dir.mkdir(parents=True, exist_ok=True)
