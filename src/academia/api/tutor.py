"""Félix, the head tutor of the web: the orchestrator adapted to a website.

En la terminal, el orquestador lanzaba las actividades directamente. En una web
no puede "tomar la pantalla", así que su herramienta `open_activity` no ejecuta
nada: anota una acción que la web convierte en un botón ("¡Vamos!") que lleva
al apartado. El modelo sigue decidiendo QUÉ recomendar; la web, CÓMO se muestra.
"""

import threading
from dataclasses import dataclass, field
from typing import Any

from academia.agents.orchestrator import AgentModel, Orchestrator, Tool
from academia.config import Settings
from academia.game_store import Course, Profile
from academia.languages import Language
from academia.skills import SkillLibrary
from academia.taxonomy import load_error_taxonomy
from academia.tools import exam_list_tool, progress_tool

SECTIONS = ("speaking", "writing", "practice")


@dataclass(frozen=True)
class Action:
    """A button the web shows under Félix's answer."""

    section: str
    label: str
    focus: str = ""


@dataclass(frozen=True)
class TutorReply:
    reply: str
    actions: list[Action]
    tools_used: list[str]


def build_web_prompt(profile: Profile, course: Course, language: Language) -> str:
    exams = (
        ", or exam writing graded with official rubrics (B2 First, C1 Advanced, IELTS)"
        if language.exam_skills
        else ""
    )
    native = profile.native_language
    return f"""You are Félix, a cheerful fox and the head tutor of a language academy (a website).
The student, {profile.name}, is learning {language.name} at level {course.level}.
Their native language is {native}.

- Always answer in {native}. Be warm, playful and brief: 1-3 short sentences. You may use one emoji.
- Plain text only: no markdown.
- The academy has three sections:
  speaking: voice conversations with characters (a barista, a job interviewer...) or free talk
  with {language.mascot_name}, the {language.name} mascot;
  writing: free writing with the mistakes underlined{exams};
  practice: grammar exercises about the student's weak points, and mock exams by CEFR level.
- Use get_progress before recommending something, and base your advice on it. Never invent data.
- Whenever you recommend a section, ALSO call open_activity in the same turn, so a button
  appears on the web page and the student can go there with one click. Then tell them in
  one sentence what they will do there."""


@dataclass
class WebTutor:
    """One conversation with Félix (per profile and language)."""

    orchestrator: Orchestrator
    actions: list[Action] = field(default_factory=list)
    tools_used: list[str] = field(default_factory=list)
    lock: threading.Lock = field(default_factory=threading.Lock)

    def ask(self, message: str) -> TutorReply:
        # El lock evita que dos peticiones a la vez mezclen la misma conversación.
        with self.lock:
            self.actions.clear()
            self.tools_used.clear()
            reply = self.orchestrator.reply(message)
            return TutorReply(reply, list(self.actions), list(self.tools_used))


def open_activity_tool(actions: list[Action]) -> Tool:
    def open_activity(arguments: dict[str, Any]) -> dict[str, Any]:
        section = str(arguments.get("section", ""))
        if section not in SECTIONS:
            raise ValueError(f"Unknown section {section!r}. Use one of: {', '.join(SECTIONS)}")
        label = str(arguments.get("label") or "¡Vamos!")[:40]
        actions.append(Action(section, label, str(arguments.get("focus") or "")[:60]))
        return {"button_shown": True, "section": section}

    return Tool(
        name="open_activity",
        description=(
            "Show the student a button that takes them to a section of the academy: "
            "speaking, writing or practice (grammar exercises and mock exams)."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "section": {"type": "string", "enum": list(SECTIONS)},
                "label": {
                    "type": "string",
                    "description": "Short, fun button text in the student's language.",
                },
                "focus": {
                    "type": "string",
                    "description": "Optional detail: a topic, a grammar category code or a level.",
                },
            },
            "required": ["section", "label"],
        },
        handler=open_activity,
    )


def create_web_tutor(
    llm: AgentModel, settings: Settings, profile: Profile, course: Course, language: Language
) -> WebTutor:
    # Listas compartidas: las herramientas escriben en ellas y WebTutor.ask las lee.
    actions: list[Action] = []
    tools_used: list[str] = []
    tools = [
        progress_tool(settings.db_path, language.name, load_error_taxonomy().labels, profile.id),
        open_activity_tool(actions),
    ]
    if language.exam_skills:
        tools.append(exam_list_tool(SkillLibrary()))
    orchestrator = Orchestrator(
        llm,
        tools,
        language=language.name,
        level=course.level,
        native_language=profile.native_language,
        on_tool_call=lambda name, arguments: tools_used.append(name),
        system_prompt=build_web_prompt(profile, course, language),
    )
    return WebTutor(orchestrator, actions, tools_used)


class TutorSessions:
    """Félix's conversations, kept in memory while the API is running."""

    def __init__(self) -> None:
        self._tutors: dict[tuple[int, str], WebTutor] = {}
        self._lock = threading.Lock()

    def get(self, key: tuple[int, str], create: Any) -> WebTutor:
        with self._lock:
            if key not in self._tutors:
                self._tutors[key] = create()
            return self._tutors[key]

    def reset(self, key: tuple[int, str]) -> None:
        with self._lock:
            self._tutors.pop(key, None)
