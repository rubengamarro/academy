"""Analyst subagent: finds the student's mistakes and writes session feedback.

Un subagente es un agente "especialista" con sus propias instrucciones y su
propio contexto. No conversa con el alumno: recibe una tarea concreta
(analiza este mensaje), la resuelve y devuelve datos estructurados.
"""

from collections.abc import Callable, Sequence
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
        "description": "Report every mistake found in the student's numbered messages.",
        "input_schema": {
            "type": "object",
            "properties": {
                "errors": {
                    "type": "array",
                    "description": "One item per mistake. Empty list if every message is correct.",
                    "items": {
                        "type": "object",
                        "properties": {
                            # Con varias frases por llamada, cada error dice de cuál es.
                            "message": {
                                "type": "integer",
                                "description": "Number of the message that has the mistake.",
                            },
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
                        "required": [
                            "message",
                            "original",
                            "correction",
                            "explanation",
                            "category",
                        ],
                    },
                },
            },
            "required": ["errors"],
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


# Cuántas frases se analizan en cada llamada. Antes era 1: cada frase pagaba el prompt
# entero (instrucciones + taxonomía). Con lotes, ese coste fijo se reparte.
BATCH_SIZE = 5

# Se llama con (mensajes analizados hasta ahora, total) para mostrar el progreso.
ProgressCallback = Callable[[int, int], None]


class AnalystAgent:
    """Analyses student messages in small batches and summarises the session."""

    def __init__(
        self,
        llm: ToolModel,
        language: str = "English",
        level: str = "B1",
        native_language: str = "Spanish",
        taxonomy: ErrorTaxonomy | None = None,
        batch_size: int = BATCH_SIZE,
    ) -> None:
        self.llm = llm
        self.language = language
        self.level = level
        self.native_language = native_language
        # La skill de taxonomía aporta las categorías y cómo usarlas.
        self.taxonomy = taxonomy or load_error_taxonomy()
        self.batch_size = max(1, batch_size)

    def analyze(self, student_text: str, tutor_context: str = "") -> list[LanguageError]:
        """Return the mistakes found in one student message."""
        return self.analyze_batch([student_text], [tutor_context])[0]

    def analyze_batch(
        self, texts: Sequence[str], contexts: Sequence[str] | None = None
    ) -> list[list[LanguageError]]:
        """Analyse several messages in ONE call. Returns one list of errors per message."""
        if not texts:
            return []
        contexts = list(contexts or [])
        lines = []
        for number, text in enumerate(texts, start=1):
            context = contexts[number - 1] if number <= len(contexts) else ""
            if context:
                lines.append(f'{number}. (Tutor had said: "{context}")\n   Student: "{text}"')
            else:
                lines.append(f'{number}. Student: "{text}"')
        prompt = "Check these messages one by one:\n\n" + "\n".join(lines)
        result = self.llm.call_tool(
            [{"role": "user", "content": prompt}],
            _report_errors_tool(self.native_language, self.taxonomy.codes),
            system=self._system_prompt(),
        )
        return _parse_errors(result, self.taxonomy, texts)

    def analyze_all(
        self,
        texts: Sequence[str],
        contexts: Sequence[str] | None = None,
        on_progress: ProgressCallback | None = None,
    ) -> list[list[LanguageError] | None]:
        """Analyse any number of messages in batches. `None` = that batch failed."""
        contexts = list(contexts or [""] * len(texts))
        results: list[list[LanguageError] | None] = []
        for start in range(0, len(texts), self.batch_size):
            if on_progress:
                on_progress(start, len(texts))
            batch = list(texts[start : start + self.batch_size])
            try:
                results += self.analyze_batch(batch, contexts[start : start + self.batch_size])
            except ValueError:
                # El modelo no devolvió el formato esperado: marcamos el lote y seguimos.
                results += [None] * len(batch)
        if on_progress:
            on_progress(len(texts), len(texts))
        return results

    def _system_prompt(self) -> str:
        return f"""You are an expert {self.language} teacher. You check messages written by a
{self.level} (CEFR) student whose native language is {self.native_language}.

Report EVERY mistake with the report_errors tool. Go through the messages one by one and
check, word by word: verb tenses and forms, subject-verb agreement, articles, prepositions,
plurals, word order, word choice, spelling and missing or extra words.
- One item per mistake, with the number of the message it belongs to.
- "original" contains only the wrong words, copied exactly from the message.
- Ignore capital letters, punctuation and style.
- Do not invent mistakes: if a message is correct, report nothing for it.
- Write every "explanation" in {self.native_language}.
- ALWAYS answer by calling report_errors (with an empty list if everything is correct).

{self.taxonomy.to_prompt(compact=True)}"""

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


def _parse_errors(
    result: dict[str, Any], taxonomy: ErrorTaxonomy, texts: Sequence[str]
) -> list[list[LanguageError]]:
    """Turn the tool input into one list of `LanguageError`s per message.

    Un modelo pequeño no siempre respeta el esquema al 100 %, así que
    validamos nosotros en vez de fiarnos.
    """
    per_message: list[list[LanguageError]] = [[] for _ in texts]
    items = result.get("errors")
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        original = str(item.get("original", "")).strip()
        correction = str(item.get("correction", "")).strip()
        if not original or not correction or original == correction:
            continue
        index = _message_index(item.get("message"), original, texts)
        if index is None:
            continue
        per_message[index].append(
            LanguageError(
                original=original,
                correction=correction,
                explanation=str(item.get("explanation", "")).strip(),
                category=taxonomy.normalize(str(item.get("category", ""))),
            )
        )
    return per_message


def _message_index(number: Any, original: str, texts: Sequence[str]) -> int | None:
    """Which message an error belongs to (0-based), or None if we can't tell.

    Nos fiamos del número si las palabras están en ese mensaje; si no, buscamos el
    mensaje que contiene esas palabras (el modelo a veces se equivoca de número).
    """
    if len(texts) == 1:
        return 0
    wanted = original.lower()
    if isinstance(number, int) and 1 <= number <= len(texts):
        if wanted in texts[number - 1].lower():
            return number - 1
    for index, text in enumerate(texts):
        if wanted in text.lower():
            return index
    if isinstance(number, int) and 1 <= number <= len(texts):
        return number - 1
    return None


def _as_text_tuple(value: Any) -> tuple[str, ...]:
    """Keep only the non-empty strings of a list (or nothing if it isn't a list)."""
    if not isinstance(value, list):
        return ()
    return tuple(str(item).strip() for item in value if str(item).strip())
