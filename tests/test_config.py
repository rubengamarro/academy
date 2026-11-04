"""Tests for settings loading. They don't need Ollama running."""

import pytest

from academia import config


@pytest.fixture(autouse=True)
def no_dotenv(monkeypatch: pytest.MonkeyPatch) -> None:
    # Evitamos que el .env real de la máquina influya en los tests.
    monkeypatch.setattr(config, "load_dotenv", lambda: None)
    for name in (
        "LLM_BASE_URL",
        "LLM_API_KEY",
        "LLM_MODEL",
        "DB_PATH",
        "WHISPER_MODEL",
        "VOICES_DIR",
    ):
        monkeypatch.delenv(name, raising=False)


def test_defaults_point_to_local_ollama() -> None:
    settings = config.load_settings()
    assert settings.llm_base_url == "http://localhost:11434"
    assert settings.llm_api_key == "ollama"
    assert settings.llm_model == "qwen3:8b"
    assert settings.db_path == "data/academia.db"
    assert settings.whisper_model == "small"
    assert settings.voices_dir == "data/voices"


def test_env_vars_override_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_BASE_URL", "https://api.anthropic.com")
    monkeypatch.setenv("LLM_API_KEY", "secret")
    monkeypatch.setenv("LLM_MODEL", "claude-sonnet-5-5")
    monkeypatch.setenv("DB_PATH", "other.db")
    settings = config.load_settings()
    assert settings.llm_base_url == "https://api.anthropic.com"
    assert settings.llm_api_key == "secret"
    assert settings.llm_model == "claude-sonnet-5-5"
    assert settings.db_path == "other.db"
