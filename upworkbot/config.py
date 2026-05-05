from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    telegram_bot_token: str
    telegram_chat_id: int
    db_path: str = "upworkbot.db"
    browser_data_dir: str = "~/.upworkbot/browser_data"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")
