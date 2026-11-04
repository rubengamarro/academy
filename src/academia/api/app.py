"""Create the FastAPI application.

Run it:  uvicorn academia.api.app:create_app --factory --reload
Docs:    http://localhost:8000/docs

(--factory: uvicorn llama a create_app() al arrancar. Así importar este módulo
no tiene efectos, como crear la base de datos, y los tests usan la suya.)
"""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from academia.api.jobs import JobManager
from academia.api.memory import MemoryStore
from academia.api.routes import jobs, meta, practice, profiles, speaking, speech, tutor, writing
from academia.api.tutor import TutorSessions
from academia.api.voice_service import VoiceService
from academia.config import Settings, load_settings
from academia.db import Database
from academia.game_store import NotFoundError
from academia.languages import UnknownLanguageError
from academia.llm import LLMClient

# La web de desarrollo (Vite) corre en otro puerto: hay que permitirle llamar a la API.
DEV_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the app. Tests pass their own settings (e.g. a temporary database)."""
    app = FastAPI(title="Academia API", version="0.1.0")
    app.state.settings = settings or load_settings()
    Database(app.state.settings.db_path).close()  # crea o migra la base al arrancar
    # Un único cliente del modelo para toda la app (es seguro usarlo desde varios hilos).
    app.state.llm = LLMClient(app.state.settings, max_tokens=2048)
    app.state.tutors = TutorSessions()  # conversaciones con Félix
    app.state.speaking = MemoryStore()  # conversaciones de speaking en curso
    app.state.jobs = JobManager()  # tareas largas en segundo plano
    app.state.voice = VoiceService(app.state.settings)  # Whisper + Piper (se cargan al usarlos)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=DEV_ORIGINS,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(NotFoundError)
    def not_found(request: Request, error: NotFoundError) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(error)})

    @app.exception_handler(UnknownLanguageError)
    def unknown_language(request: Request, error: UnknownLanguageError) -> JSONResponse:
        # p. ej. un idioma desconocido en la URL
        return JSONResponse(status_code=400, content={"detail": str(error)})

    app.include_router(meta.router)
    app.include_router(profiles.router)
    app.include_router(tutor.router)
    app.include_router(speaking.router)
    app.include_router(speech.router)
    app.include_router(writing.router)
    app.include_router(practice.router)
    app.include_router(jobs.router)
    return app
