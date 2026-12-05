"""应用配置（pydantic-settings，支持 .env 覆盖）。"""
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "云账 Cloud Accounting"
    # 开发/测试默认 SQLite；生产可切换 PostgreSQL，如：
    # postgresql+asyncpg://user:pass@localhost/cloud_accounting
    database_url: str = "sqlite+aiosqlite:///./cloud_accounting.db"
    secret_key: str = "dev-secret-key-change-me-in-production-please-32bytes-min"

    # LLM 可插拔：mock（规则引擎兜底）/ openai（通用兼容接口）
    llm_provider: str = "mock"
    llm_api_key: str = ""
    llm_base_url: str = ""
    llm_model: str = ""

    # OCR 可插拔：mock / rapidocr
    ocr_provider: str = "mock"

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
