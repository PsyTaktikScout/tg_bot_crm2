from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    bot_token: str = ""
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o"
    stripe_api_key: str = ""
    google_credentials_file: str = ""
    google_sheets_id: str = ""
    company_name: str = "YourCompany"
    company_description: str = ""
    company_tone: str = "friendly and professional"

    max_validation_attempts: int = 3
