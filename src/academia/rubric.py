"""Exam rubrics loaded from the `exam-*` skills."""

import math
import tomllib
from dataclasses import dataclass

from academia.skills import SkillLibrary

EXAM_SKILL_PREFIX = "exam-"


@dataclass(frozen=True)
class Criterion:
    code: str
    label: str
    description: str
    bands: tuple[tuple[int, str], ...]  # (nota, descripción), de mayor a menor


@dataclass(frozen=True)
class Rubric:
    """A skill's marking guide plus the scoring rules from rubric.toml."""

    skill_name: str
    exam: str
    instructions: str
    min_words: int
    max_words: int  # 0 = sin máximo
    min_score: int
    max_score: int
    scoring: str  # "sum" o "average"
    criteria: tuple[Criterion, ...]

    @property
    def max_final_score(self) -> float:
        if self.scoring == "sum":
            return float(self.max_score * len(self.criteria))
        return float(self.max_score)

    @property
    def word_limit(self) -> str:
        if self.max_words:
            return f"{self.min_words}-{self.max_words} words"
        return f"at least {self.min_words} words"

    def within_word_limit(self, word_count: int) -> bool:
        if word_count < self.min_words:
            return False
        return not self.max_words or word_count <= self.max_words

    def final_score(self, scores: list[int]) -> float:
        """Combine the criterion scores following the rubric's scoring rule.

        Esta cuenta la hace el código, no el modelo: los LLM se equivocan
        con la aritmética y aquí queremos un resultado exacto.
        """
        if self.scoring == "sum":
            return float(sum(scores))
        average = sum(scores) / len(scores)
        return math.floor(average * 2 + 0.5) / 2  # redondeo a la media banda más cercana

    def to_prompt(self) -> str:
        """The rubric as text for the examiner's system prompt."""
        lines = [
            f"Exam: {self.exam}. Length: {self.word_limit}.",
            f"Score each criterion from {self.min_score} to {self.max_score}.",
        ]
        for criterion in self.criteria:
            lines += ["", f"## {criterion.code}: {criterion.description}"]
            lines += [f"- Band {score}: {text}" for score, text in criterion.bands]
        return "\n".join(lines)


@dataclass(frozen=True)
class ExamTask:
    """A practice writing task that ships with an exam skill (tasks.toml)."""

    id: str
    kind: str
    title: str
    prompt: str


def load_tasks(skill_name: str, library: SkillLibrary | None = None) -> list[ExamTask]:
    library = library or SkillLibrary()
    try:
        data = tomllib.loads(library.resource(skill_name, "tasks.toml"))
    except FileNotFoundError:
        return []  # un examen sin enunciados de ejemplo también vale
    return [ExamTask(**item) for item in data.get("tasks", [])]


def exam_skill_names(library: SkillLibrary | None = None) -> list[str]:
    """Names of the skills that contain an exam rubric."""
    library = library or SkillLibrary()
    return [s.name for s in library.catalogue() if s.name.startswith(EXAM_SKILL_PREFIX)]


def load_rubric(skill_name: str, library: SkillLibrary | None = None) -> Rubric:
    """Load an exam skill (SKILL.md instructions + rubric.toml)."""
    library = library or SkillLibrary()
    data = tomllib.loads(library.resource(skill_name, "rubric.toml"))
    criteria = tuple(
        Criterion(
            code=item["code"],
            label=item.get("label", item["code"]),
            description=item.get("description", ""),
            bands=tuple(
                sorted(
                    ((int(score), text) for score, text in item.get("bands", {}).items()),
                    reverse=True,
                )
            ),
        )
        for item in data.get("criteria", [])
    )
    if not criteria:
        raise ValueError(f"Rubric {skill_name!r} has no criteria.")
    scoring = data.get("scoring", "sum")
    if scoring not in ("sum", "average"):
        raise ValueError(f"Unknown scoring rule {scoring!r} in {skill_name!r}.")
    return Rubric(
        skill_name=skill_name,
        exam=data.get("exam", skill_name),
        instructions=library.instructions(skill_name),
        min_words=int(data.get("min_words", 0)),
        max_words=int(data.get("max_words", 0)),
        min_score=int(data.get("min_score", 0)),
        max_score=int(data["max_score"]),
        scoring=scoring,
        criteria=criteria,
    )
