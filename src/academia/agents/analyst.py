"""Analyst subagent: finds the student's mistakes and writes session feedback.

Un subagente es un agente "especialista" con sus propias instrucciones y su
propio contexto. No conversa con el alumno: recibe una tarea concreta
(analiza este mensaje), la resuelve y devuelve datos estructurados.
"""

from dataclasses import dataclass
from typing import Any, Protocol

from anthropic.types import MessageParam, ToolParam

from academia.taxonomy import ErrorTaxonomy, load_error_taxonomy


class ToolModel(Protocol):
    """Anything that can answer through a tool. `LLMClient` fits; tests use a fake."""

    def call_tool(
        self, messages: list[MessageParam], tool: ToolParam, system: str = ""
    ) -> dict[str, Any]: ...


@dataclass(frozen=True)
class LanguageError:
    """One mistake in a student's message."""

    original: str
    correction: str
    explanation: str
    category: str


@dataclass(frozen=True)
class Feedback:
    """Overall comments for the end-of-session report."""

    summary: str
    strengths: tuple[str, ...]
    tips: tuple[str, ...]


def _report_errors_tool(native_language: str, categories: list[str]) -> ToolParam:
    return {
        "name": "report_errors",
        "description": "Report every mistake found in the student's message.",
        "input_schema": {
            "type": "object",
            "properties": {
                # Decidir primero "¿es correcto?" reduce los errores inventados.
                "message_is_correct": {
                    "type": "boolean",
                    "description": "True only if the message has no mistakes at all.",
                },
                "errors": {
                    "type": "array",
                    "description": "One item per mistake. Empty list if the message is correct.",
                    "items": {
                        "type": "object",
                        "properties": {
                            "original": {
                                "type": "string",
                                "description": "Only the wrong words, copied exactly.",
                            },
                            "correction": {
                                "type": "string",
                                "description": "The corrected words.",
                            },
                            "explanation": {
                                "type": "string",
                                "description": f"One short sentence written in {native_language}.",
                            },
                            "category": {"type": "string", "enum": categories},
                        },
                        "required": ["original", "correction", "explanation", "category"],
                    },
                },
            },
            "required": ["message_is_correct", "errors"],
        },
    }


def _feedback_tool(native_language: str) -> ToolParam:
    text_list = {"type": "array", "items": {"type": "string"}}
    in_language = f"Written in {native_language}."
    return {
        "name": "give_feedback",
        "description": f"Give the student feedback on the session, written in {native_language}.",
        "input_schema": {
            "type": "object",
            "properties": {
                "summary": {
                    "type": "string",
                    "description": f"2-3 encouraging sentences about the session. {in_language}",
                },
                "strengths": {
                    **text_list,
                    "description": f"1-3 things the student did well. {in_language}",
                },
                "tips": {
                    **text_list,
                    "description": f"1-3 concrete things to practise next. {in_language}",
                },
            },
            "required": ["summary", "strengths", "tips"],
        },
    }


class AnalystAgent:
    """Analyses student messages one by one and summarises the session."""

    def __init__(
        self,
        llm: ToolModel,
        language: str = "English",
        level: str = "B1",
        native_language: str = "Spanish",
        taxonomy: ErrorTaxonomy | None = None,
    ) -> None:
        self.llm = llm
        self.language = language
        self.level = level
        self.native_language = native_language
        # La skill de taxonomía aporta las categorías y cómo usarlas.
        self.taxonomy = taxonomy or load_error_taxonomy()

    def analyze(self, student_text: str, tutor_context: str = "") -> list[LanguageError]:
        """Return the mistakes found in one student message."""
        system = f"""You are an expert {self.language} teacher. You analyse messages written by a
{self.level} (CEFR) student whose native language is {self.native_language}.

Report the student's mistakes with the report_errors tool:
- One item per mistake. Never group several mistakes into one item.
- "original" contains only the wrong words, copied exactly from the message.
- Ignore capital letters, punctuation and style.
- Check every verb: its tense (words like "yesterday", "last" or "ago" need a past tense)
  and its agreement with the subject ("he/she/it" needs "-s" or "doesn't").
- Do not invent mistakes: a correct sentence is reported as correct.
- Write every "explanation" in {self.native_language}.
- First decide "message_is_correct". If it is true, "errors" must be [].
- ALWAYS answer by calling report_errors, also when the message is correct.
  Never answer with plain text.

{self.taxonomy.to_prompt()}"""
        prompt = f'Student wrote: "{student_text}"'
        if tutor_context:
            prompt = f'Tutor said: "{tutor_context}"\n{prompt}'
        result = self.llm.call_tool(
            [{"role": "user", "content": prompt}],
            _report_errors_tool(self.native_language, self.taxonomy.codes),
            system=system,
        )
        return _parse_errors(result, self.taxonomy)

    def give_feedback(self, student_messages: list[str], errors: list[LanguageError]) -> Feedback:
        """Write overall feedback for the whole session."""
        system = f"""You are a kind and encouraging {self.language} teacher. A {self.level} (CEFR)
student has just finished a conversation practice session. Give them feedback with the
give_feedback tool. Write everything in {self.native_language}. Be specific: refer to what
they actually wrote and to their mistakes. It was a written chat, so never comment on
pronunciation, accent or speaking."""
        messages_text = "\n".join(f"- {text}" for text in student_messages)
        errors_text = (
            "\n".join(f"- {e.original} -> {e.correction} ({e.category})" for e in errors)
            or "- (no mistakes found)"
        )
        prompt = (
            f"Student messages:\n{messages_text}\n\nMistakes found:\n{errors_text}\n\n"
            f"Remember: summary, strengths and tips must all be written in {self.native_language}."
        )
        result = self.llm.call_tool(
            [{"role": "user", "content": prompt}],
            _feedback_tool(self.native_language),
            system=system,
        )
        return Feedback(
            summary=str(result.get("summary", "")).strip(),
            strengths=_as_text_tuple(result.get("strengths")),
            tips=_as_text_tuple(result.get("tips")),
        )


def _parse_errors(result: dict[str, Any], taxonomy: ErrorTaxonomy) -> list[LanguageError]:
    """Turn the tool input into `LanguageError`s, skipping anything malformed.

    Un modelo pequeño no siempre respeta el esquema al 100 %, así que
    validamos nosotros en vez de fiarnos.
    """
    if result.get("message_is_correct") is True:
        return []
    errors: list[LanguageError] = []
    items = result.get("errors")
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        original = str(item.get("original", "")).strip()
        correction = str(item.get("correction", "")).strip()
        if not original or not correction or original == correction:
            continue
        errors.append(
            LanguageError(
                original=original,
                correction=correction,
                explanation=str(item.get("explanation", "")).strip(),
                category=taxonomy.normalize(str(item.get("category", ""))),
            )
        )
    return errors


def _as_text_tuple(value: Any) -> tuple[str, ...]:
    """Keep only the non-empty strings of a list (or nothing if it isn't a list)."""
    if not isinstance(value, list):
        return ()
    return tuple(str(item).strip() for item in value if str(item).strip())
