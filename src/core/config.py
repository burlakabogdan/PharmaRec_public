import os
from typing import Literal
from functools import lru_cache
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    # Database
    SUPABASE_URL: str
    SUPABASE_KEY: str
    DATABASE_URL: str

    # Universal LLM Config
    # Options: "openai", "anthropic", "google"
    ACTIVE_LLM_PROVIDER: str = "openai"
    CRITIC_LLM: str = "openai"
    OPENAI_API_KEY: str | None = None
    ANTHROPIC_API_KEY: str | None = None
    GOOGLE_API_KEY: str | None = None
    GROQ_API_KEY: str | None = None

    # --- ARCHETYPES & MODEL MAPPING ---
    
    # 1. FLAGSHIP (SOTA)
    MODEL_FLAGSHIP_OPENAI: str = "gpt-5.2-pro-2025-12-11"
    MODEL_FLAGSHIP_ANTHROPIC: str = "claude-opus-4-5-20251101"
    MODEL_FLAGSHIP_GOOGLE: str = "models/gemini-3-pro-preview"

    # 2. EFFICIENCY (Cost/Speed)
    MODEL_EFFICIENCY_OPENAI: str = "gpt-5-mini-2025-08-07"
    MODEL_EFFICIENCY_ANTHROPIC: str = "claude-haiku-4-5-20251001"
    MODEL_EFFICIENCY_GOOGLE: str = "models/gemini-2.5-flash"

    # 3. REASONING / DEEP RESEARCH
    MODEL_REASONING_OPENAI_LOGIC: str = "o3-2025-04-16"
    MODEL_REASONING_OPENAI_RESEARCH: str = "o4-mini-deep-research-2025-06-26"
    MODEL_REASONING_GOOGLE_RESEARCH: str = "models/deep-research-pro-preview-12-2025"

    # 4. SOVEREIGN (Open Source via Groq)
    MODEL_SOVEREIGN_OPEN_GPT: str = "openai/gpt-oss-120b"
    MODEL_SOVEREIGN_LLAMA_NEXT: str = "meta-llama/llama-4-scout-17b-16e-instruct"
    MODEL_SOVEREIGN_LLAMA_STABLE: str = "llama-3.3-70b-versatile"

    # Embedding
    EMBEDDING_PROVIDER: str = "openai"
    EMBEDDING_MODEL: str = "text-embedding-3-small"
    EMBEDDING_DIMENSIONS: int = 1536

    PHARMAREC_RECOMMEND_DOC_SCOPE_MODE: Literal["global", "doc_scoped", "hybrid"] = "global"
    PHARMAREC_RECOMMEND_DOC_SCOPE_WHEN_MISSING: Literal["global", "error"] = "global"
    PHARMAREC_RECOMMEND_HYBRID_MIN_CANDIDATES: int = 1
    PHARMAREC_RECOMMEND_HYBRID_MIN_TREATS_ROWS: int = 1

    @property
    def MODEL_CONFIG(self) -> dict:
        return {
            "flagship": {
                "openai": self.MODEL_FLAGSHIP_OPENAI,
                "anthropic": self.MODEL_FLAGSHIP_ANTHROPIC,
                "google": self.MODEL_FLAGSHIP_GOOGLE
            },
            "efficiency": {
                "openai": self.MODEL_EFFICIENCY_OPENAI,
                "anthropic": self.MODEL_EFFICIENCY_ANTHROPIC,
                "google": self.MODEL_EFFICIENCY_GOOGLE
            },
            "reasoning": {
                "openai_logic": self.MODEL_REASONING_OPENAI_LOGIC,
                "openai_research": self.MODEL_REASONING_OPENAI_RESEARCH,
                "google_research": self.MODEL_REASONING_GOOGLE_RESEARCH
            },
            "sovereign": {
                "open_gpt": self.MODEL_SOVEREIGN_OPEN_GPT,
                "llama_next": self.MODEL_SOVEREIGN_LLAMA_NEXT,
                "llama_stable": self.MODEL_SOVEREIGN_LLAMA_STABLE
            }
        }

    @property
    def EMBEDDING_CONFIG(self) -> dict:
        return {
            "provider": self.EMBEDDING_PROVIDER,
            "model": self.EMBEDDING_MODEL,
            "dimensions": self.EMBEDDING_DIMENSIONS
        }

    # Models (Mapped to Settings for backward compatibility)
    @property
    def MODEL_OPENAI(self) -> str: return self.MODEL_FLAGSHIP_OPENAI
    @property
    def MODEL_OPENAI_BASELINE(self) -> str: return self.MODEL_EFFICIENCY_OPENAI
    @property
    def MODEL_OPENAI_REASONER(self) -> str: return self.MODEL_REASONING_OPENAI_LOGIC
    @property
    def MODEL_ANTHROPIC(self) -> str: return self.MODEL_FLAGSHIP_ANTHROPIC
    @property
    def MODEL_GOOGLE(self) -> str: return self.MODEL_FLAGSHIP_GOOGLE
    @property
    def MODEL_GROQ(self) -> str: return self.MODEL_SOVEREIGN_LLAMA_STABLE

    # System
    CRITIC_THRESHOLD: float = 0.1

    class Config:
        env_file = ".env"
        extra = "ignore"

@lru_cache
def get_settings():
    return Settings()
