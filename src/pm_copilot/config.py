from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"
    pm_copilot_data_dir: Path = Path.home() / ".pm-copilot"

    @property
    def db_path(self) -> Path:
        return self.pm_copilot_data_dir / "projects.db"


settings = Settings()
