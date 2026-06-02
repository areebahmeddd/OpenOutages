from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    STATE: str = "Karnataka"
    DATABASE_URL: str
    REDIS_URL: str = "redis://localhost:6379/0"
    REPORTER_SALT: str = "dev-salt-change-me"
    RATE_LIMIT_MINUTES: int = 10
    AGGREGATOR_INTERVAL_SECONDS: int = 60
    SCRAPER_INTERVAL_SECONDS: int = 21600

    OUTAGE_REPORT_THRESHOLD: int = 4
    OUTAGE_REPORTER_THRESHOLD: int = 3
    POSSIBLE_OUTAGE_THRESHOLD: int = 2
    REPORT_WINDOW_MINUTES: int = 30


settings = Settings()
