"""Grammar subagent: creates practice exercises about the student's weak points.

El subagente recibe una categoría de la taxonomía (p. ej. `verb_tense`) y los
últimos errores reales del alumno en esa categoría (de la base de datos), y
genera ejercicios a medida. Corregir las respuestas lo hace el código, no el
modelo: es una comparación exacta y así es instantáneo y fiable.
"""

import random
import re
from dataclasses import dataclass
from typing import Any

from anthropic.types import ToolParam

from academia.agents.analyst import LanguageError, ToolModel
from academia.taxonomy import ErrorCategory, ErrorTaxonomy, load_error_taxonomy

GAP = "___"
OPTION_LETTERS = "abcd"


@dataclass(frozen=True)
class Exercise:
    """A multiple-choice gap-fill exercise."""

    sentence: str  # contiene GAP una vez
    options: tuple[str, ...]
    answer: str  # siempre es una de las opciones
    explanation: str

    def resolve(self, given: str) -> str | None:
        """Turn what the student typed (text, number or letter) into an option.

        Primero el texto exacto: en un ejercicio de artículos las opciones pueden
        ser "a" y "an", y escribir "a" debe significar la palabra, no la opción a).
        """
        given = given.strip().lower()
        for option in self.options:
            if option.lower() == given:
                return option
        given = given.rstrip(").")
        if given.isdigit() and 1 <= int(given) <= len(self.options):
            return self.options[int(given) - 1]
        if len(given) == 1 and given in OPTION_LETTERS[: len(self.options)]:
            return self.options[OPTION_LETTERS.index(given)]
        return None

    def is_correct(self, option: str) -> bool:
        return option == self.answer


def exercises_tool(native_language: str) -> ToolParam:
    return {
        "name": "create_exercises",
        "description": "Create multiple-choice gap-fill grammar exercises.",
        "input_schema": {
            "type": "object",
            "properties": {
                "exercises": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "full_sentence": {
                                "type": "string",
                                "description": "The complete correct sentence, without a gap.",
                            },
                            "sentence": {
                                "type": "string",
                                "description": f"The same sentence with exactly one gap: {GAP}.",
                            },
                            "options": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "3 possible answers for the gap. Only one correct.",
                            },
                            "answer": {
                                "type": "string",
                                "description": "The correct option, copied exactly.",
                            },
                            "explanation": {
                                "type": "string",
                                "description": f"Why, in one sentence in {native_language}.",
                            },
                        },
                        "required": [
                            "full_sentence",
                            "sentence",
                            "options",
                            "answer",
                            "explanation",
                        ],
                    },
                }
            },
            "required": ["exercises"],
        },
    }


class GrammarAgent:
    """Creates grammar exercises for one error category."""

    def __init__(
        self,
        llm: ToolModel,
        language: str = "English",
        level: str = "B1",
        native_language: str = "Spanish",
        taxonomy: ErrorTaxonomy | None = None,
        rng: random.Random | None = None,
    ) -> None:
        self.llm = llm
        self.language = language
        self.level = level
        self.native_language = native_language
        self.taxonomy = taxonomy or load_error_taxonomy()
        self.rng = rng or random.Random()

    def category(self, code: str) -> ErrorCategory:
        for category in self.taxonomy.categories:
            if category.code == code:
                return category
        raise ValueError(f"Unknown category {code!r}. Use one of: {', '.join(self.taxonomy.codes)}")

    def create_exercises(
        self, category_code: str, count: int = 5, student_errors: list[LanguageError] | None = None
    ) -> list[Exercise]:
        """Ask the model for `count` exercises and keep only the valid ones."""
        category = self.category(category_code)
        examples = "\n".join(f"  - {example}" for example in category.examples)
        system = f"""You are a {self.language} teacher. You write grammar practice for a
{self.level} (CEFR) student whose native language is {self.native_language}.

Create exercises about this kind of mistake:
{category.code}: {category.description}
Examples:
{examples}

Rules:
- First write "full_sentence": a complete, natural and correct sentence in {self.language},
  suitable for {self.level}.
- Then write "sentence": the same sentence with the practised word(s) replaced by {GAP}.
- Give 3 options: the correct answer and 2 wrong forms of the same word (e.g. went/go/goes).
- "answer" must be copied exactly from "options".
- Every sentence must be different. Do not copy the student's sentences.
- Write each "explanation" in {self.native_language}.
- Answer only by calling create_exercises."""
        # Pedimos uno de más porque descartaremos los que no pasen la validación
        # (cada ejercicio extra son segundos de espera en CPU).
        prompt = f"Create {count + 1} exercises."
        if student_errors:
            mistakes = "\n".join(f"- {e.original} -> {e.correction}" for e in student_errors)
            prompt += (
                f"\nThe student recently made these mistakes; practise the same points:\n{mistakes}"
            )

        result = self.llm.call_tool(
            [{"role": "user", "content": prompt}],
            exercises_tool(self.native_language),
            system=system,
        )
        exercises = parse_exercises(result, self.rng)[:count]
        if not exercises:
            raise ValueError("The model did not create any valid exercise.")
        return exercises


def _normalize(text: str) -> str:
    """Lowercase, single spaces and no final punctuation, to compare sentences."""
    return " ".join(text.lower().split()).rstrip(".!?")


def parse_exercises(
    result: dict[str, Any], rng: random.Random, key: str = "exercises"
) -> list[Exercise]:
    """Validate gap-fill exercises; drop the broken ones and shuffle the options.

    Barajamos en el código porque los modelos suelen poner la respuesta
    correcta siempre en la primera posición. Lo reutiliza el simulacro de examen.
    """
    exercises: list[Exercise] = []
    items = result.get(key)
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        # Normalizamos cualquier "____" (2 o más guiones bajos) a GAP.
        sentence = re.sub(r"_{2,}", GAP, str(item.get("sentence", "")).strip())
        raw_options = item.get("options")
        options = [str(o).strip() for o in raw_options] if isinstance(raw_options, list) else []
        options = list(dict.fromkeys(o for o in options if o))  # sin vacíos ni repetidos
        answer = str(item.get("answer", "")).strip()
        matching = [o for o in options if o.lower() == answer.lower()]
        if sentence.count(GAP) != 1 or not 2 <= len(options) <= 4 or len(matching) != 1:
            continue
        # Autocomprobación: el hueco relleno con la respuesta debe dar la frase completa.
        full_sentence = str(item.get("full_sentence", "")).strip()
        if full_sentence and _normalize(sentence.replace(GAP, matching[0])) != _normalize(
            full_sentence
        ):
            continue
        rng.shuffle(options)
        exercises.append(
            Exercise(
                sentence=sentence,
                options=tuple(options),
                answer=matching[0],
                explanation=str(item.get("explanation", "")).strip(),
            )
        )
    return exercises
