"""Application settings loaded from environment variables (and the `.env` file)."""

import os
from dataclasses import dataclass

from dotenv import load_dotenv

# Valores por defecto: apuntan a Ollama en local.
DEFAULT_PROVIDER = "ollama"  # "ollama" (gratis, en tu ordenador) o "claude" (API de pago)
PROVIDERS = ("ollama", "claude")
DEFAULT_BASE_URL = "http://localhost:11434"
DEFAULT_API_KEY = "ollama"
DEFAULT_MODEL = "qwen3:8b"
DEFAULT_DB_PATH = "data/academia.db"
DEFAULT_WHISPER_MODEL = "small"  # tiny, base, small, medium...: más grande = mejor y más lento
DEFAULT_VOICES_DIR = "data/voices"
# Segundos máximos por llamada al modelo: mejor un error claro que una espera infinita.
DEFAULT_TIMEOUT = 300.0


@dataclass(frozen=True)
class Settings:
    """App settings. Immutable so nobody changes them by accident."""

    llm_base_url: str  # dirección de Ollama (con Claude se usa la de Anthropic)
    llm_api_key: str
    llm_model: str
    db_path: str = DEFAULT_DB_PATH
    whisper_model: str = DEFAULT_WHISPER_MODEL
    voices_dir: str = DEFAULT_VOICES_DIR
    # Al final: los campos nuevos van detrás para no descolocar a quien pasa los
    # valores por posición (los tests lo hacen con la ruta de la base de datos).
    llm_provider: str = DEFAULT_PROVIDER
    llm_timeout: float = DEFAULT_TIMEOUT


def load_settings() -> Settings:
    """Read settings from `.env` / environment variables, falling back to defaults."""
    # load_dotenv no pisa variables que ya existan en el entorno.
    load_dotenv()
    provider = os.getenv("LLM_PROVIDER", DEFAULT_PROVIDER).strip().lower()
    if provider not in PROVIDERS:
        raise ValueError(f"LLM_PROVIDER={provider!r} no existe. Usa uno de: {', '.join(PROVIDERS)}")
    return Settings(
        llm_base_url=os.getenv("LLM_BASE_URL", DEFAULT_BASE_URL),
        llm_api_key=os.getenv("LLM_API_KEY", DEFAULT_API_KEY),
        llm_model=os.getenv("LLM_MODEL", DEFAULT_MODEL),
        llm_provider=provider,
        llm_timeout=float(os.getenv("LLM_TIMEOUT", DEFAULT_TIMEOUT)),
        db_path=os.getenv("DB_PATH", DEFAULT_DB_PATH),
        whisper_model=os.getenv("WHISPER_MODEL", DEFAULT_WHISPER_MODEL),
        voices_dir=os.getenv("VOICES_DIR", DEFAULT_VOICES_DIR),
    )
