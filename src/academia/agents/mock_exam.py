"""Mock exam subagent: writes a practice exam for a CEFR level.

Genera dos partes, cada una con una llamada al modelo y una herramienta con
su esquema: "Use of Language" (huecos con opciones) y comprensión lectora
(un texto + preguntas). Como siempre, validamos lo que devuelve el modelo y
descartamos lo que no cuadra antes de enseñárselo al alumno.
"""

import random
from dataclasses import dataclass
from typing import Any

from anthropic.types import ToolParam

from academia.agents.analyst import ToolModel
from academia.agents.grammar import GAP, Exercise, exercises_tool, parse_exercises

# Nivel -> rasgos para que el modelo ajuste la dificultad.
LEVEL_HINTS = {
    "A1": "very simple everyday words and present tenses",
    "A2": "simple past, comparatives, common phrasal verbs, everyday topics",
    "B1": "present perfect, conditionals 1 and 2, linking words, opinions",
    "B2": "passive voice, reported speech, conditionals 3, collocations, phrasal verbs",
    "C1": "inversion, advanced collocations, idioms, nuanced vocabulary, complex linkers",
    "C2": "rare idioms, subtle differences in meaning, very formal and very informal register",
}


@dataclass(frozen=True)
class ReadingQuestion:
    question: str
    options: tuple[str, ...]
    answer: str
    explanation: str


@dataclass(frozen=True)
class Reading:
    title: str
    text: str
    questions: tuple[ReadingQuestion, ...]


def _reading_tool(native_language: str) -> ToolParam:
    return {
        "name": "create_reading",
        "description": "Create a reading comprehension task for a language exam.",
        "input_schema": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "text": {"type": "string", "description": "The reading text, 150-250 words."},
                "questions": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "question": {"type": "string"},
                            "options": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "4 options.",
                            },
                            "answer": {
                                "type": "string",
                                "description": "The correct option, copied exactly.",
                            },
                            "explanation": {
                                "type": "string",
                                "description": f"Why (quote the text), in {native_language}.",
                            },
                        },
                        "required": ["question", "options", "answer", "explanation"],
                    },
                },
            },
            "required": ["title", "text", "questions"],
        },
    }


class MockExamAgent:
    def __init__(
        self,
        llm: ToolModel,
        language: str = "English",
        level: str = "B1",
        native_language: str = "Spanish",
        rng: random.Random | None = None,
    ) -> None:
        self.llm = llm
        self.language = language
        self.level = level
        self.native_language = native_language
        self.rng = rng or random.Random()

    def _system(self, task: str) -> str:
        hint = LEVEL_HINTS.get(self.level, "")
        return f"""You are an expert {self.language} examiner who writes official-style exams.
Write a {task} for a {self.level} (CEFR) exam. Typical {self.level} content: {hint}.
Everything the student reads is in {self.language}; explanations are in {self.native_language}.
Each question has exactly one correct answer and plausible wrong options.
Answer only by calling the tool."""

    def use_of_language(self, count: int = 6) -> list[Exercise]:
        # Reutilizamos la herramienta de los ejercicios de gramática: con el modelo local es
        # la que mejor funciona (con una propia, muy parecida, Ollama devolvía respuestas
        # vacías). Lo que cambia es el prompt: temas variados y dificultad de examen.
        result = self.llm.call_tool(
            [
                {
                    "role": "user",
                    "content": (
                        f"Create {count} exercises mixing grammar and vocabulary topics. "
                        f"First write the complete correct sentence, then the same one with {GAP}."
                    ),
                }
            ],
            exercises_tool(self.native_language),
            system=self._system("Use of Language part"),
        )
        questions = parse_exercises(result, self.rng)[:count]
        if len(questions) < 3:
            raise ValueError("The model did not create enough valid questions.")
        return questions

    def reading(self, count: int = 4) -> Reading:
        result = self.llm.call_tool(
            [
                {
                    "role": "user",
                    "content": f"Write an interesting text (150-250 words) and {count} questions.",
                }
            ],
            _reading_tool(self.native_language),
            system=self._system("reading comprehension part"),
        )
        reading = _parse_reading(result, self.rng)
        if len(reading.text.split()) < 60 or len(reading.questions) < 2:
            raise ValueError("The model did not create a valid reading task.")
        return Reading(reading.title, reading.text, reading.questions[:count])


def _parse_reading(result: dict[str, Any], rng: random.Random) -> Reading:
    questions = []
    items = result.get("questions")
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        raw = item.get("options")
        options = (
            list(dict.fromkeys(str(o).strip() for o in raw if str(o).strip()))
            if isinstance(raw, list)
            else []
        )
        answer = str(item.get("answer", "")).strip()
        matching = [o for o in options if o.lower() == answer.lower()]
        question = str(item.get("question", "")).strip()
        if not question or not 2 <= len(options) <= 5 or len(matching) != 1:
            continue
        rng.shuffle(options)
        questions.append(
            ReadingQuestion(
                question, tuple(options), matching[0], str(item.get("explanation", "")).strip()
            )
        )
    return Reading(
        title=str(result.get("title", "")).strip() or "Reading",
        text=str(result.get("text", "")).strip(),
        questions=tuple(questions),
    )
