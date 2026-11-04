"""Examiner subagent: grades a piece of writing with an exam rubric skill.

El examinador no sabe nada de ningún examen por sí mismo: todo lo que sabe
(criterios, bandas, límite de palabras, cómo se calcula la nota) lo saca de
la skill que se le pide cargar. Para añadir un examen nuevo basta con crear
otra carpeta en `skills/`, sin tocar este código.
"""

from dataclasses import dataclass
from typing import Any

from anthropic.types import ToolParam

from academia.agents.analyst import ToolModel
from academia.rubric import Rubric, load_rubric
from academia.skills import SkillLibrary


@dataclass(frozen=True)
class CriterionResult:
    code: str
    label: str
    score: int
    max_score: int
    comment: str


@dataclass(frozen=True)
class WritingEvaluation:
    exam: str
    word_count: int
    word_limit: str
    within_word_limit: bool
    criteria: tuple[CriterionResult, ...]
    final_score: float
    max_final_score: float
    summary: str
    improvements: tuple[str, ...]


def count_words(text: str) -> int:
    return len(text.split())


def _evaluation_tool(rubric: Rubric, native_language: str) -> ToolParam:
    """Build the tool schema from the rubric: one field per criterion."""
    in_language = f"Written in {native_language}."
    properties: dict[str, Any] = {
        criterion.code: {
            "type": "object",
            "description": f"{criterion.label}: {criterion.description}",
            "properties": {
                # Primero el comentario y luego la nota: razonar antes de puntuar.
                "comment": {
                    "type": "string",
                    "description": f"One or two sentences that justify the score. {in_language}",
                },
                "score": {
                    "type": "integer",
                    "minimum": rubric.min_score,
                    "maximum": rubric.max_score,
                },
            },
            "required": ["comment", "score"],
        }
        for criterion in rubric.criteria
    }
    properties["summary"] = {
        "type": "string",
        "description": f"2-3 sentences with an overall assessment. {in_language}",
    }
    properties["improvements"] = {
        "type": "array",
        "items": {"type": "string"},
        "description": f"2-3 concrete things to improve in the next text. {in_language}",
    }
    return {
        "name": "submit_evaluation",
        "description": f"Submit the marks for a {rubric.exam} text.",
        "input_schema": {"type": "object", "properties": properties, "required": list(properties)},
    }


class ExaminerAgent:
    """Loads an exam skill and grades a text with it."""

    def __init__(
        self, llm: ToolModel, native_language: str = "Spanish", library: SkillLibrary | None = None
    ) -> None:
        self.llm = llm
        self.native_language = native_language
        self.library = library or SkillLibrary()

    def evaluate(self, exam_skill: str, text: str, task: str = "") -> WritingEvaluation:
        rubric = load_rubric(exam_skill, self.library)  # aquí se "abre" la skill
        word_count = count_words(text)
        system = f"""You are an experienced and fair examiner. Follow this marking guide:

{rubric.instructions}

{rubric.to_prompt()}

Write every comment, the summary and the improvements in {self.native_language}.
Answer only by calling submit_evaluation."""
        task_text = task.strip() or "(No task given: judge the content from the text itself.)"
        prompt = (
            f"Task:\n{task_text}\n\n"
            f"Candidate's text ({word_count} words; required: {rubric.word_limit}):\n"
            f'"""\n{text.strip()}\n"""'
        )
        result = self.llm.call_tool(
            [{"role": "user", "content": prompt}],
            _evaluation_tool(rubric, self.native_language),
            system=system,
        )
        return _parse_evaluation(result, rubric, word_count)


def _parse_evaluation(result: dict[str, Any], rubric: Rubric, word_count: int) -> WritingEvaluation:
    """Validate the tool input and compute the final score in code."""
    criteria = []
    for criterion in rubric.criteria:
        item = result.get(criterion.code)
        if not isinstance(item, dict) or "score" not in item:
            raise ValueError(f"The examiner did not score {criterion.code!r}.")
        try:
            score = round(float(item["score"]))
        except (TypeError, ValueError):
            raise ValueError(f"Invalid score for {criterion.code!r}: {item['score']!r}") from None
        criteria.append(
            CriterionResult(
                code=criterion.code,
                label=criterion.label,
                score=min(max(score, rubric.min_score), rubric.max_score),
                max_score=rubric.max_score,
                comment=str(item.get("comment", "")).strip(),
            )
        )

    improvements = result.get("improvements")
    return WritingEvaluation(
        exam=rubric.exam,
        word_count=word_count,
        word_limit=rubric.word_limit,
        within_word_limit=rubric.within_word_limit(word_count),
        criteria=tuple(criteria),
        final_score=rubric.final_score([c.score for c in criteria]),
        max_final_score=rubric.max_final_score,
        summary=str(result.get("summary", "")).strip(),
        improvements=tuple(str(x).strip() for x in improvements if str(x).strip())
        if isinstance(improvements, list)
        else (),
    )
