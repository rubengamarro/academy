"""General information: health check and the list of languages."""

from fastapi import APIRouter

from academia.api.deps import SettingsDep
from academia.api.schemas import LanguageOut
from academia.languages import LANGUAGES

router = APIRouter(prefix="/api", tags=["meta"])


@router.get("/health")
def health(settings: SettingsDep) -> dict[str, str | bool]:
    """Quick check that the API is alive (and which model it uses)."""
    return {
        "status": "ok",
        "llm_model": settings.llm_model,
        "llm_provider": settings.llm_provider,
        "llm_local": settings.llm_provider == "ollama",
    }


@router.get("/languages")
def list_languages() -> list[LanguageOut]:
    return [LanguageOut.of(language) for language in LANGUAGES]
