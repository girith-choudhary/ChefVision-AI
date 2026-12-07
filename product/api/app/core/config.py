from pathlib import Path

from pydantic_settings import BaseSettings


API_ROOT = Path(__file__).resolve().parents[2]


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
    deepgram_api_key: str = ""
    deepgram_stt_model: str = "nova-3"
    deepgram_stt_language: str = "en"
    deepgram_tts_model: str = "flux-haley-en"
    voice_input_sample_rate: int = 16_000
    voice_output_sample_rate: int = 24_000
    document_classification_text_limit: int = 120_000
    cors_origins: list[str] = ["*"]

    model_config = {
        "env_file": API_ROOT / ".env",
        "env_file_encoding": "utf-8",
    }


settings = Settings()
