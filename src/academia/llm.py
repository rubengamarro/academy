"""Thin wrapper around the official `anthropic` SDK.

Ollama exposes an Anthropic-compatible Messages API, so the same code works
against a local model or the real Claude API: only the settings change.
"""

import anthropic

from academia.config import Settings, load_settings


def create_client(settings: Settings) -> anthropic.Anthropic:
    """Build an Anthropic client pointing at the configured base URL."""
    return anthropic.Anthropic(base_url=settings.llm_base_url, api_key=settings.llm_api_key)


def extract_text(message: anthropic.types.Message) -> str:
    """Join the text blocks of a response.

    Una respuesta es una lista de "bloques". qwen3 puede devolver bloques
    `thinking` (su razonamiento interno) además de los `text`; aquí nos
    quedamos solo con el texto final.
    """
    return "".join(block.text for block in message.content if block.type == "text").strip()


def ask(prompt: str, settings: Settings | None = None, max_tokens: int = 1024) -> str:
    """Send a single user message to the model and return its text reply."""
    settings = settings or load_settings()
    client = create_client(settings)
    message = client.messages.create(
        model=settings.llm_model,
        max_tokens=max_tokens,
        messages=[{"role": "user", "content": prompt}],
    )
    return extract_text(message)
