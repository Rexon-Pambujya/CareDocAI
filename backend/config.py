from functools import lru_cache
from typing import Optional
import os

from dotenv import load_dotenv
from pydantic import BaseModel, Field

load_dotenv()


class Settings(BaseModel):
    llm_provider: str = Field(default=os.getenv("LLM_PROVIDER", "mock"))
    llm_model: str = Field(default=os.getenv("LLM_MODEL", "llama-3.3-70b-versatile"))
    groq_api_key: Optional[str] = Field(default=os.getenv("GROQ_API_KEY"))
    groq_model: str = Field(default=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"))
    openai_api_key: Optional[str] = Field(default=os.getenv("OPENAI_API_KEY"))
    ollama_base_url: str = Field(default=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"))
    backend_url: str = Field(default=os.getenv("BACKEND_URL", "http://localhost:8000"))
    api_key: Optional[str] = Field(default=os.getenv("API_KEY"))
    allowed_origins: str = Field(default=os.getenv("ALLOWED_ORIGINS", "*"))
    enable_cors: bool = Field(default=os.getenv("ENABLE_CORS", "true").lower() == "true")
    database_url: str = Field(default=os.getenv("DATABASE_URL", "sqlite:///./caredoc.db"))
    evaluation_enabled: bool = Field(default=os.getenv("EVALUATION_ENABLED", "true").lower() == "true")
    human_review_threshold: float = Field(default=float(os.getenv("HUMAN_REVIEW_THRESHOLD", 0.7)))
    asr_model: str = Field(default=os.getenv("ASR_MODEL", "small"))
    asr_lang: str = Field(default=os.getenv("ASR_LANG", "en"))
    fastapi_port: int = Field(default=int(os.getenv("FASTAPI_PORT", 8000)))
    data_dir: str = Field(default=os.getenv("DATA_DIR", "./data"))


@lru_cache
def get_settings() -> Settings:
    return Settings()
