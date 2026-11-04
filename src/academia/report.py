"""End-of-session report: data, Markdown rendering and saving to disk."""

from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from academia.agents.analyst import Feedback, LanguageError
from academia.agents.examiner import WritingEvaluation


@dataclass(frozen=True)
class MessageAnalysis:
    """What the analyst found in one student message."""

    student_text: str
    errors: tuple[LanguageError, ...]
    failed: bool = False  # True si el analista no pudo analizar este mensaje


@dataclass(frozen=True)
class SessionReport:
    """Everything needed to show the student how the session went."""

    language: str
    level: str
    started_at: datetime
    finished_at: datetime
    analyses: tuple[MessageAnalysis, ...]
    feedback: Feedback | None
    # code -> nombre para el alumno (viene de la skill de taxonomía)
    category_labels: dict[str, str] = field(default_factory=dict)

    @property
    def total_messages(self) -> int:
        return len(self.analyses)

    @property
    def errors(self) -> list[LanguageError]:
        return [error for analysis in self.analyses for error in analysis.errors]

    @property
    def errors_by_category(self) -> dict[str, int]:
        """Error count per category, most frequent first."""
        return dict(Counter(error.category for error in self.errors).most_common())


def render_markdown(report: SessionReport) -> str:
    """Turn the report into Markdown (readable in the terminal and as a file)."""
    minutes = max(1, round((report.finished_at - report.started_at).total_seconds() / 60))
    lines = [
        f"# Informe de sesión — {report.language} ({report.level})",
        "",
        f"{report.started_at:%d/%m/%Y %H:%M} · {minutes} min · "
        f"{report.total_messages} mensajes · {len(report.errors)} errores",
    ]

    if report.feedback:
        lines += ["", "## Resumen", "", report.feedback.summary]
        lines += _bullet_section("Lo que has hecho bien", report.feedback.strengths)
        lines += _bullet_section("Para practicar", report.feedback.tips)

    if report.errors_by_category:
        lines += ["", "## Errores por tipo", ""]
        lines += [
            f"- {report.category_labels.get(category, category)}: {count}"
            for category, count in report.errors_by_category.items()
        ]

    lines += ["", "## Correcciones", ""]
    for number, analysis in enumerate(report.analyses, start=1):
        lines.append(f"{number}. “{analysis.student_text}”")
        if analysis.failed:
            lines.append("   - (no se pudo analizar este mensaje)")
        elif not analysis.errors:
            lines.append("   - ✓ Sin errores")
        for error in analysis.errors:
            lines.append(
                f"   - ~~{error.original}~~ → **{error.correction}** — {error.explanation}"
            )
    return "\n".join(lines) + "\n"


def _bullet_section(title: str, items: tuple[str, ...]) -> list[str]:
    if not items:
        return []
    return ["", f"## {title}", "", *(f"- {item}" for item in items)]


def save_report(report: SessionReport, directory: Path = Path("reports")) -> Path:
    """Write the report as a Markdown file and return its path."""
    filename = f"{report.started_at:%Y-%m-%d_%H%M%S}_{report.language.lower()}.md"
    return save_markdown(render_markdown(report), filename, directory)


def save_markdown(content: str, filename: str, directory: Path = Path("reports")) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / filename
    path.write_text(content, encoding="utf-8")
    return path


def render_evaluation(evaluation: WritingEvaluation) -> str:
    """Turn a writing evaluation into Markdown."""
    final = f"{evaluation.final_score:g}/{evaluation.max_final_score:g}"
    words = f"{evaluation.word_count} palabras (requerido: {evaluation.word_limit})"
    if not evaluation.within_word_limit:
        words += " ⚠ fuera del límite"
    lines = [
        f"# Corrección — {evaluation.exam}",
        "",
        f"**Nota: {final}** · {words}",
        "",
        "## Criterios",
        "",
    ]
    for criterion in evaluation.criteria:
        lines.append(
            f"- **{criterion.label}: {criterion.score}/{criterion.max_score}** — "
            f"{criterion.comment}"
        )
    if evaluation.summary:
        lines += ["", "## Valoración general", "", evaluation.summary]
    lines += _bullet_section("Para mejorar", evaluation.improvements)
    return "\n".join(lines) + "\n"
