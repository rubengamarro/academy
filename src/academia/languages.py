"""Every language the academy teaches, with its mascot and voice settings.

Es el único sitio donde se define un idioma: la API, la voz y la web leen
de aquí. Para añadir un idioma basta con añadir una entrada a LANGUAGES.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Language:
    code: str  # código corto, el que usa la web en las URLs ("en", "es"...)
    name: str  # nombre en inglés: es el que reciben los agentes en sus prompts
    native_name: str  # cómo se llama el idioma en ese idioma
    label: str  # cómo lo ve el alumno en la web (en español)
    flag: str
    mascot: str  # clave del dibujo de la mascota en la web
    mascot_name: str
    whisper_code: str  # idioma que escucha Whisper
    piper_voice: str  # voz de Piper: <idioma>_<región>-<nombre>-<calidad>
    exam_skills: tuple[str, ...] = ()  # skills con rúbrica de examen oficial para este idioma


LANGUAGES: tuple[Language, ...] = (
    Language("en", "English", "English", "Inglés", "🇬🇧", "bulldog", "Winston",
             "en", "en_US-lessac-medium",
             ("exam-b2-first-writing", "exam-c1-advanced-writing", "exam-ielts-writing-task2")),
    Language("es", "Spanish", "Español", "Español", "🇪🇸", "bull", "Ferdinando",
             "es", "es_ES-davefx-medium"),
    Language("fr", "French", "Français", "Francés", "🇫🇷", "rooster", "Gaston",
             "fr", "fr_FR-siwis-medium"),
    Language("de", "German", "Deutsch", "Alemán", "🇩🇪", "dachshund", "Fritz",
             "de", "de_DE-thorsten-medium"),
    Language("it", "Italian", "Italiano", "Italiano", "🇮🇹", "wolf", "Luna",
             "it", "it_IT-paola-medium"),
    Language("pt", "Portuguese", "Português", "Portugués", "🇵🇹", "toucan", "Tico",
             "pt", "pt_BR-faber-medium"),
    Language("zh", "Chinese", "中文", "Chino", "🇨🇳", "panda", "Bao",
             "zh", "zh_CN-huayan-medium"),
    Language("ca", "Catalan", "Català", "Catalán", "🟨🟥", "donkey", "Pere",
             "ca", "ca_ES-upc_ona-medium"),
)  # fmt: skip


class UnknownLanguageError(ValueError):
    """The academy does not teach that language."""


def get_language(key: str) -> Language:
    """Find a language by code ("en") or by English name ("English"), case-insensitive."""
    key = key.strip().lower()
    for language in LANGUAGES:
        if key in (language.code, language.name.lower()):
            return language
    supported = ", ".join(language.code for language in LANGUAGES)
    raise UnknownLanguageError(f"Unknown language {key!r}. Supported: {supported}")
