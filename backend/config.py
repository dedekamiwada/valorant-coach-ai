from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    groq_api_key: str = ""
    groq_model: str = "llama-3.1-70b-versatile"

    ollama_host: str = "http://localhost:11434"
    ollama_vision_model: str = "llava"
    ollama_embed_model: str = "nomic-embed-text"

    henrik_api_key: str = ""
    henrik_api_base: str = "https://api.henrikdev.xyz/valorant"

    chroma_persist_path: str = "./database/chroma"
    upload_dir: str = "./uploads"

    frame_interval_seconds: int = 2
    max_frames_per_round: int = 60
    min_video_resolution: int = 1080
    confidence_threshold_rules: float = 0.75

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"

    @property
    def groq_configured(self) -> bool:
        return bool(self.groq_api_key and self.groq_api_key != "gsk_...")

    @property
    def henrik_configured(self) -> bool:
        return bool(self.henrik_api_key and self.henrik_api_key != "HDEV-...")


@lru_cache()
def get_settings() -> Settings:
    return Settings()
