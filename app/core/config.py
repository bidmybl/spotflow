from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Spotflow"
    environment: str = "local"
    database_url: str = "postgresql+asyncpg://spotflow:spotflow@localhost:5432/spotflow"
    redis_url: str = "redis://localhost:6379/0"
    jwt_secret: str = "replace-me"
    access_token_minutes: int = 15
    refresh_token_days: int = 30

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()
