from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DB_USER: str
    DB_PASSWORD: str
    DB_HOST: str
    DB_NAME: str
    DB_DRIVER: str = "ODBC Driver 17 for SQL Server"

    LLM_URL: str
    LLM_API_KEY: str
    LLM_TEMPERATURE: float = 0.2
    LLM_MAX_TOKENS: int = 800


settings = Settings()
