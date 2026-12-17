"""Speaking: talk with a character or with the language mascot, then get the report."""

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

import anthropic
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from academia.agents.analyst import AnalystAgent
from academia.agents.conversation import ConversationAgent
from academia.api.deps import LlmDep, SettingsDep, StoreDep
from academia.api.jobs import JobManager, Report
from academia.api.memory import MemoryStore
from academia.api.schemas import XpGainOut
from academia.characters import load_cast
from academia.db import Database
from academia.game_store import GameStore
from academia.languages import Language, get_language
from academia.report import SessionReport
from academia.session import TutoringSession
from academia.taxonomy import load_error_taxonomy

router = APIRouter(prefix="/api/speaking", tags=["speaking"])


class Partner(BaseModel):
    """Who the student is talking to (shown in the web)."""

    kind: str  # "character" o "mascot"
    id: str
    name: str
    emoji: str
    color: str
    title: str
    scene: str


@dataclass
class SpeakingSession:
    profile_id: int
    language: Language
    partner: Partner
    session: TutoringSession


class StartIn(BaseModel):
    profile_id: int
    language: str
    character_id: str | None = None
    topic_id: str | None = None


class StartOut(BaseModel):
    session_id: str
    partner: Partner


class MessageIn(BaseModel):
    text: str = Field(min_length=1, max_length=1000)


def _sessions(request: Request) -> MemoryStore[SpeakingSession]:
    return request.app.state.speaking


def _jobs(request: Request) -> JobManager:
    return request.app.state.jobs


def _get(request: Request, session_id: str) -> SpeakingSession:
    try:
        return _sessions(request).get(session_id)
    except KeyError:
        raise HTTPException(
            404, "This conversation does not exist (was the API restarted?)"
        ) from None


@router.get("/cast")
def cast() -> dict[str, list[dict[str, str]]]:
    """Characters and free-talk topics for the speaking menu."""
    data = load_cast()
    return {
        "characters": [
            {k: getattr(c, k) for k in ("id", "name", "emoji", "color", "title", "scene")}
            for c in data.characters
        ],
        "topics": [{"id": t.id, "emoji": t.emoji, "label": t.label} for t in data.topics],
    }


@router.post("/sessions")
def start_session(data: StartIn, request: Request, store: StoreDep, llm: LlmDep) -> StartOut:
    language = get_language(data.language)
    profile = store.get_profile(data.profile_id)
    course = store.get_course(profile.id, language.code)
    people = load_cast()
    try:
        if data.character_id:
            character = people.character(data.character_id)
            scenario = people.character_scenario(character)
            partner = Partner(
                kind="character",
                id=character.id,
                name=character.name,
                emoji=character.emoji,
                color=character.color,
                title=character.title,
                scene=character.scene,
            )
        else:
            topic = people.topic(data.topic_id or "free")
            scenario = people.mascot_scenario(language, topic)
            partner = Partner(
                kind="mascot",
                id=language.mascot,
                name=language.mascot_name,
                emoji=topic.emoji,
                color="grape",
                title=f"Charla con {language.mascot_name}",
                scene=topic.label,
            )
    except KeyError as error:
        raise HTTPException(404, str(error)) from None

    tutor = ConversationAgent(llm, language=language.name, level=course.level, scenario=scenario)
    analyst = AnalystAgent(
        llm, language=language.name, level=course.level, native_language=profile.native_language
    )
    session = SpeakingSession(profile.id, language, partner, TutoringSession(tutor, analyst))
    return StartOut(session_id=_sessions(request).add(session), partner=partner)


def _as_stream(chunks: Iterator[str]) -> StreamingResponse:
    """Send the reply to the browser chunk by chunk (it shows it as it arrives)."""

    def generate() -> Iterator[str]:
        try:
            yield from chunks
        except anthropic.APIError as error:
            # A mitad de stream ya no se puede cambiar el código HTTP: lo avisamos en el texto.
            yield f"\n⚠️ Error del modelo: {error}"

    return StreamingResponse(generate(), media_type="text/plain; charset=utf-8")


@router.post("/sessions/{session_id}/start")
def greet(session_id: str, request: Request) -> StreamingResponse:
    return _as_stream(_get(request, session_id).session.start())


@router.post("/sessions/{session_id}/messages")
def send(session_id: str, data: MessageIn, request: Request) -> StreamingResponse:
    return _as_stream(_get(request, session_id).session.send(data.text.strip()))


@router.post("/sessions/{session_id}/finish")
def finish(session_id: str, request: Request, settings: SettingsDep) -> dict[str, str]:
    """Start the report job: the analyst reviews every message (slow on CPU)."""
    speaking = _get(request, session_id)
    sessions = _sessions(request)  # la tarea corre después de que esta petición termine
    labels = load_error_taxonomy().labels

    def task(report: Report) -> dict[str, Any]:
        total = len(speaking.session.turns)
        if total == 0:
            return {"report": None, "xp": None}

        def on_progress(done: int, count: int) -> None:
            # El analista revisa los mensajes por lotes; al acabar queda el resumen final.
            message = (
                "Escribiendo tus consejos..."
                if done == count
                else f"Revisando tus mensajes ({done} de {count} listos)..."
            )
            report(0.05 + 0.8 * done / count, message)

        result = speaking.session.finish(on_progress)
        report(0.95, "Guardando tu progreso...")
        with Database(settings.db_path) as db:
            db.save_session(result, speaking.profile_id)
            gain = GameStore(db).add_xp(
                speaking.profile_id, speaking.language.code, "conversation_message", times=total
            )
        sessions.remove(session_id)
        return {
            "report": report_json(result, labels),
            "xp": XpGainOut.of(gain).model_dump(mode="json"),
        }

    return {"job_id": _jobs(request).submit(task).id}


def report_json(report: SessionReport, labels: dict[str, str]) -> dict[str, Any]:
    def error_json(error: Any) -> dict[str, str]:
        return {
            "original": error.original,
            "correction": error.correction,
            "explanation": error.explanation,
            "category": error.category,
            "label": labels.get(error.category, error.category),
        }

    feedback = report.feedback
    return {
        "total_messages": report.total_messages,
        "total_errors": len(report.errors),
        "messages": [
            {
                "text": a.student_text,
                "failed": a.failed,
                "errors": [error_json(e) for e in a.errors],
            }
            for a in report.analyses
        ],
        "errors_by_category": [
            {"category": c, "label": labels.get(c, c), "count": n}
            for c, n in report.errors_by_category.items()
        ],
        "feedback": (
            {"summary": feedback.summary, "strengths": feedback.strengths, "tips": feedback.tips}
            if feedback
            else None
        ),
    }
