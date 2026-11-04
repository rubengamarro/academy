"""Which Whisper language code and which Piper voice to use for each language.

Los datos viven en `academia.languages` (el registro central de idiomas).
"""

from academia.languages import get_language


def whisper_language(language: str) -> str | None:
    """Whisper code for `language`, or None to let Whisper detect it."""
    try:
        return get_language(language).whisper_code
    except ValueError:
        return None


def piper_voice(language: str) -> str:
    """Default Piper voice for `language` (raises ValueError if unknown)."""
    return get_language(language).piper_voice
