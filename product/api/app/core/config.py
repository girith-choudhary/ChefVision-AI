from pathlib import Path

from pydantic_settings import BaseSettings


API_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = API_ROOT.parent.parent


class Settings(BaseSettings):
    app_name: str = "ChefVision API"
    database_url: str = ""
    database_admin_url: str = ""
    debug: bool = True
    database_null_pool: bool = False
    database_pool_size: int = 10
    database_max_overflow: int = 20
    database_pool_timeout: int = 30
    database_pool_recycle_seconds: int = 300
    meta_base_url: str = "https://api.meta.ai/v1"
    meta_api: str = ""  # META_API from .env — Meta (Llama) API key
    meta_model: str = "muse-ember-1.1"
    meta_sam_model: str = "sam-3.1"
    subq_api_key: str = ""
    subq_base_url: str = "https://api.subq.ai/v1"
    subq_decision_model: str = "subq-snap-1.3"
    reducto_api_key: str = ""
    reducto_model: str = "r-1"
    deepgram_api_key: str = ""
    deepgram_stt_model: str = "nova-3"
    deepgram_stt_language: str = "en"
    deepgram_tts_model: str = "flux-haley-en"
    voice_input_sample_rate: int = 16_000
    voice_output_sample_rate: int = 24_000
    document_classification_text_limit: int = 120_000
    cors_origins: list[str] = ["*"]
    agents_runtime_enabled: bool = False
    agents_temporal_enabled: bool = False
    agents_scheduler_enabled: bool = False
    agents_rabbit_consumer_enabled: bool = False
    checklists_scheduler_enabled: bool = False
    redis_url: str = "redis://localhost:6379/0"
    rabbitmq_url: str = "amqp://guest:guest@localhost:5672/%2F"
    temporal_host: str = "localhost:7233"
    temporal_namespace: str = "default"
    temporal_task_queue: str = "chefvision-agents"
    agents_redis_stream: str = "agents:jobs"
    agents_rabbit_exchange: str = "chefvision.events"
    agents_max_redis_attempts: int = 3
    auth_jwt_secret: str = ""
    auth_jwt_algorithm: str = "HS256"
    auth_token_ttl_hours: int = 12
    auth_jwt_issuer: str = ""
    auth_jwt_audience: str = ""
    auth_jwks_url: str = ""
    frontend_url: str = "http://localhost:3000"
    password_reset_code_ttl_minutes: int = 10
    password_reset_secret: str = ""
    email_provider: str = ""
    email_from: str = ""
    resend_api_key: str = ""
    sendio_api_key: str = ""
    sendio_from: str = ""
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    aws_endpoint_url_s3: str = ""
    aws_region: str = ""
    object_storage_bucket: str = "documents"
    document_url_ttl_seconds: int = 3600

    model_config = {
        "env_file": (API_ROOT / ".env", REPO_ROOT / ".env.local"),
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }

    @property
    def admin_database_url(self) -> str:
        return self.database_admin_url or self.database_url


settings = Settings()
