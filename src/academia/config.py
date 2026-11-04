"""Application settings loaded from environment variables (and the `.env` file)."""

import os
from dataclasses import dataclass

from dotenv import load_dotenv

# Valores por defecto: apuntan a Ollama en local.
DEFAULT_BASE_URL = "http://localhost:11434"
DEFAULT_API_KEY = "ollama"
DEFAULT_MODEL = "qwen3:8b"
DEFAULT_DB_PATH = "data/academia.db"


@dataclass(frozen=True)
class Settings:
    """App settings. Immutable so nobody changes them by accident."""

    llm_base_url: str
    llm_api_key: str
    llm_model: str
    db_path: str = DEFAULT_DB_PATH


def load_settings() -> Settings:
    """Read settings from `.env` / environment variables, falling back to defaults."""
    # load_dotenv no pisa variables que ya existan en el entorno.
    load_dotenv()
    return Settings(
        llm_base_url=os.getenv("LLM_BASE_URL", DEFAULT_BASE_URL),
        llm_api_key=os.getenv("LLM_API_KEY", DEFAULT_API_KEY),
        llm_model=os.getenv("LLM_MODEL", DEFAULT_MODEL),
        db_path=os.getenv("DB_PATH", DEFAULT_DB_PATH),
    )
