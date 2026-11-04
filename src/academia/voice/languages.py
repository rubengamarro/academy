"""Which Whisper language code and which Piper voice to use for each language."""

# Código ISO que Whisper usa para saber en qué idioma escuchar.
WHISPER_CODES = {
    "english": "en",
    "spanish": "es",
    "french": "fr",
    "german": "de",
    "italian": "it",
    "portuguese": "pt",
}

# Una voz de Piper por idioma: <idioma>_<región>-<nombre>-<calidad>.
# Lista completa: https://huggingface.co/rhasspy/piper-voices
PIPER_VOICES = {
    "english": "en_US-lessac-medium",
    "spanish": "es_ES-davefx-medium",
    "french": "fr_FR-siwis-medium",
    "german": "de_DE-thorsten-medium",
    "italian": "it_IT-paola-medium",
    "portuguese": "pt_BR-faber-medium",
}


def whisper_language(language: str) -> str | None:
    """Whisper code for `language`, or None to let Whisper detect it."""
    return WHISPER_CODES.get(language.strip().lower())


def piper_voice(language: str) -> str:
    """Default Piper voice for `language`."""
    try:
        return PIPER_VOICES[language.strip().lower()]
    except KeyError:
        supported = ", ".join(sorted(PIPER_VOICES))
        raise ValueError(f"No voice for {language!r}. Supported: {supported}") from None
