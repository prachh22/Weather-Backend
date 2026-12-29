from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Weather Backend"
    app_version: str = "0.1.0"
    debug: bool = False

    host: str = "0.0.0.0"
    port: int = 8000

    log_level: str = "info"

    geocoding_api_url: str = "https://geocoding-api.open-meteo.com/v1"
    forecast_api_url: str = "https://api.open-meteo.com/v1"


settings = Settings()
