"""Application settings loaded from environment variables."""
from __future__ import annotations

from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    entsoe_api_key: str = ""
    anthropic_api_key: str = ""
    openai_api_key: str = ""

    database_url: str = "sqlite:///./data/market_intel.db"

    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    alert_email_recipients: str = ""

    slack_webhook_url: str = ""

    use_llm: bool = True
    use_real_data: bool = True
    confidence_threshold: str = "medium"
    dashboard_port: int = 8501

    default_markets: List[str] = ["DE", "AT", "BE", "ES", "UK"]

    @property
    def has_entsoe(self) -> bool:
        return bool(self.entsoe_api_key and self.entsoe_api_key != "your_entsoe_transparency_api_key_here")

    @property
    def has_anthropic(self) -> bool:
        return bool(self.anthropic_api_key and self.anthropic_api_key != "your_anthropic_api_key_here")

    @property
    def has_openai(self) -> bool:
        return bool(self.openai_api_key and self.openai_api_key != "your_openai_api_key_here")

    @property
    def has_llm(self) -> bool:
        return self.has_anthropic or self.has_openai

    @property
    def email_recipients_list(self) -> List[str]:
        if not self.alert_email_recipients:
            return []
        return [r.strip() for r in self.alert_email_recipients.split(",") if r.strip()]


settings = Settings()
