"""Chat with Félix, the head tutor, on the course home page."""

from fastapi import APIRouter, Request, status
from pydantic import BaseModel, Field

from academia.api.deps import LlmDep, SettingsDep, StoreDep
from academia.api.tutor import TutorSessions, create_web_tutor
from academia.languages import get_language

router = APIRouter(prefix="/api/tutor", tags=["tutor"])


class MessageIn(BaseModel):
    message: str = Field(min_length=1, max_length=500)


class ActionOut(BaseModel):
    section: str
    label: str
    focus: str


class TutorReplyOut(BaseModel):
    reply: str
    actions: list[ActionOut]
    tools_used: list[str]


def _sessions(request: Request) -> TutorSessions:
    return request.app.state.tutors


@router.post("/{profile_id}/{language}/messages")
def send_message(
    profile_id: int,
    language: str,
    data: MessageIn,
    request: Request,
    store: StoreDep,
    settings: SettingsDep,
    llm: LlmDep,
) -> TutorReplyOut:
    """Run the orchestrator's agent loop for one message (it may take a while on CPU)."""
    lang = get_language(language)
    profile = store.get_profile(profile_id)
    course = store.get_course(profile_id, lang.code)
    tutor = _sessions(request).get(
        (profile_id, lang.code), lambda: create_web_tutor(llm, settings, profile, course, lang)
    )
    answer = tutor.ask(data.message)
    return TutorReplyOut(
        reply=answer.reply,
        actions=[
            ActionOut(section=a.section, label=a.label, focus=a.focus) for a in answer.actions
        ],
        tools_used=answer.tools_used,
    )


@router.delete("/{profile_id}/{language}", status_code=status.HTTP_204_NO_CONTENT)
def reset(profile_id: int, language: str, request: Request) -> None:
    """Forget the conversation with Félix (start from scratch)."""
    _sessions(request).reset((profile_id, get_language(language).code))
