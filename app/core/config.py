from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional

class Settings(BaseSettings):
    # App
    APP_NAME: str = "BeautyAgent"
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"

    # Supabase
    SUPABASE_URL: str
    SUPABASE_KEY: str

    # Telegram
    TELEGRAM_BOT_TOKEN: str
    TELEGRAM_WEBHOOK_SECRET: str

    # YClients
    YCLIENTS_PARTNER_TOKEN: Optional[str] = None
    YCLIENTS_MERCHANT_ID: Optional[str] = None

    # Tenant Configuration (Single Tenant Mode)
    FIXED_TENANT_ID: Optional[str] = None

    # LLM / AI
    OPENAI_API_KEY: str
    LLM_MODEL: str = "gpt-4o-mini"
    LLM_TEMPERATURE: float = 0.0

    # LangSmith Observability
    LANGCHAIN_TRACING_V2: bool = False
    LANGCHAIN_API_KEY: Optional[str] = None
    LANGCHAIN_PROJECT: str = "beauty-salon-bot"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
