from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "ChefVision API"
    database_url: str = "postgresql://localhost:5432/chefvision"
    debug: bool = True
    meta_api: str = ""  # META_API from .env — Meta (Llama) API key
    meta_model: str = "Llama-4-Maverick-17B-128E-Instruct-FP8"
    subq_api_key: str = ""
    subq_base_url: str = "https://api.subq.ai/v1"
    subq_decision_model: str = "subq-snap-1.3"
    reducto_api_key: str = ""
    reducto_model: str = "r-1"
    document_classification_text_limit: int = 120_000
    cors_origins: list[str] = ["*"]

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
