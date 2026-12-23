"""Configuration management for KisanRoute AI backend."""

from functools import lru_cache
from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    log_level: str = "INFO"
    request_timeout_seconds: float = 6.0
    cache_ttl_seconds: int = 600
    max_discovery_radius_km: int = 250
    frontend_url: str = "http://localhost:5173"

    # AI
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    # Weather & Mandi Prices
    openweather_api_key: str = ""
    data_gov_api_key: str = Field(
        default="",
        validation_alias=AliasChoices("DATA_GOV_IN_API_KEY", "DATA_GOV_API_KEY"),
    )
    data_gov_resource_id: str = "9ef84268-d588-465a-a308-a864a43d0070"

    # Geocoding & Routing
    geocoding_provider: str = "auto"
    geocoding_api_key: str = ""
    lgd_resource_id: str = ""
    lgd_data_path: str = ""
    routing_provider: str = "osrm"
    routing_api_key: str = ""
    enable_live_routing: bool = True

    # Storage
    mongodb_uri: str = ""
    mongodb_db_name: str = "kisanroute_ai"

    # Notifications (Telegram + optional SMS)
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    sms_provider: str = ""
    sms_api_key: str = ""

    # Server-Side TTS (edge_tts free fallback or google_cloud with GOOGLE_TTS_API_KEY)
    tts_provider: str = "edge_tts"
    google_tts_api_key: str = ""

    @property
    def has_gemini(self) -> bool:
        return bool(self.gemini_api_key.strip())

    @property
    def has_openweather(self) -> bool:
        return bool(self.openweather_api_key.strip())

    @property
    def has_data_gov(self) -> bool:
        return bool(self.data_gov_api_key.strip())

    @property
    def has_telegram(self) -> bool:
        return bool(self.telegram_bot_token.strip() and self.telegram_chat_id.strip())

    @property
    def has_sms(self) -> bool:
        return bool(self.sms_provider.strip() and self.sms_api_key.strip())

    @property
    def has_mongodb(self) -> bool:
        return bool(self.mongodb_uri.strip())


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
