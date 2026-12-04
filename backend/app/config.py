from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_ROOT = Path(__file__).resolve().parents[2]
_BACKEND = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    runtime_mode: str = "local"  # local | cloud (default local)
    service_role: str = "api"  # api | worker
    load_models_on_startup: bool = False
    database_url: str = f"sqlite:///{(_BACKEND / 'storage' / 'narrator.db').as_posix()}"
    redis_url: str = "redis://localhost:6379/0"
    audio_dir: Path = _BACKEND / "storage" / "audio"
    upload_dir: Path = _BACKEND / "storage" / "uploads"
    piper_voice_dir: Path = _ROOT / "piper_voices"
    piper_voice_name: str = "en_US-libritts-high"
    data_dir: Path = _ROOT / "data"
    hf_home: Path = Path.home() / ".cache" / "huggingface"
    caption_model_id: str = "Salesforce/blip-image-captioning-base"
    vqa_model_id: str = "Salesforce/blip-vqa-base"
    embedding_model_id: str = "sentence-transformers/all-MiniLM-L6-v2"
    local_llm_model_id: str = "stub-local-llm"
    stt_model_id: str = "faster-whisper-base"
    max_page_bytes: int = 2_000_000
    page_fetch_timeout_s: float = 15.0
    max_redirects: int = 5
    min_static_text_chars: int = 40
    job_timeout_s: float = 120.0
    model_cache_size: int = 4
    session_ttl_hours: int = 24
    retention_default: str = "24h"  # session | 24h | 7d
    minio_endpoint: str = "localhost:9000"
    minio_access_key: str = "minioadmin"
    minio_secret_key: str = "minioadmin"
    minio_bucket: str = "narrator"
    minio_secure: bool = False
    cloud_api_base: str = ""
    cloud_api_key: str = ""
    encryption_master_key: str = "dev-only-change-me-32bytes!!!!"
    log_json: bool = True
    otel_enabled: bool = False
    prometheus_enabled: bool = True


@lru_cache
def get_settings() -> Settings:
    return Settings()
