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

    # 短信验证码：mock（本地联调）/ aliyun（阿里云短信 API）
    sms_provider: str = "mock"
    aliyun_access_key_id: str = ""
    aliyun_access_key_secret: str = ""
    sms_sign_name: str = "长沙市岳麓区联腾"
    sms_template_code: str = "SMS_512875645"
    sms_region: str = "cn-qingdao"
    # 联调时固定验证码（仅 mock 模式生效，留空则随机）
    sms_mock_code: str = ""
    sms_code_ttl: int = 300
    sms_resend_seconds: int = 60

    # 演示数据接口（仅开发/测试使用；生产环境设为 false）
    enable_demo_endpoint: bool = True
    # 月结前是否强制要求凭证依据完整（生产环境建议 true）
    require_evidence_on_close: bool = False

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
