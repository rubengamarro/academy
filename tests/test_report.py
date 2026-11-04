"""Tests for the end-of-session report and the writing evaluation report."""

from datetime import datetime
from pathlib import Path

from academia.agents.analyst import Feedback, LanguageError
from academia.agents.examiner import CriterionResult, WritingEvaluation
from academia.report import (
    MessageAnalysis,
    SessionReport,
    render_evaluation,
    render_markdown,
    save_report,
)


def make_report() -> SessionReport:
    go = LanguageError("go", "went", "Usa el pasado.", "verb_tense")
    were = LanguageError("were", "was", "Water es singular.", "subject_verb_agreement")
    days = LanguageError("every days", "every day", "Every va con singular.", "noun_number")
    gone = LanguageError("I go", "I went", "Pasado.", "verb_tense")
    return SessionReport(
        language="English",
        level="B1",
        started_at=datetime(2026, 11, 4, 10, 0),
        finished_at=datetime(2026, 11, 4, 10, 12),
        analyses=(
            MessageAnalysis("Yesterday I go and the water were cold.", (go, were)),
            MessageAnalysis("I eat it every days. Then I go home.", (days, gone)),
            MessageAnalysis("I'm fine.", ()),
            MessageAnalysis("???", (), failed=True),
        ),
        feedback=Feedback("Buen trabajo.", ("Frases claras",), ("Repasa el pasado simple",)),
        category_labels={"verb_tense": "Tiempo verbal", "noun_number": "Singular y plural"},
    )


def test_counts_and_categories() -> None:
    report = make_report()

    assert report.total_messages == 4
    assert len(report.errors) == 4
    assert report.errors_by_category == {
        "verb_tense": 2,
        "subject_verb_agreement": 1,
        "noun_number": 1,
    }


def test_markdown_contains_the_key_parts() -> None:
    text = render_markdown(make_report())

    assert "# Informe de sesión — English (B1)" in text
    assert "12 min · 4 mensajes · 4 errores" in text
    assert "Buen trabajo." in text
    assert "- Frases claras" in text
    assert "- Tiempo verbal: 2" in text
    assert "- subject_verb_agreement: 1" in text  # sin etiqueta -> se muestra el código
    assert "~~go~~ → **went** — Usa el pasado." in text
    assert "✓ Sin errores" in text
    assert "no se pudo analizar" in text


def test_report_without_feedback_has_no_summary() -> None:
    report = make_report()
    report = SessionReport(**{**report.__dict__, "feedback": None})

    assert "## Resumen" not in render_markdown(report)


def test_save_report_writes_a_markdown_file(tmp_path: Path) -> None:
    path = save_report(make_report(), directory=tmp_path / "reports")

    assert path.name == "2026-11-04_100000_english.md"
    assert path.read_text(encoding="utf-8") == render_markdown(make_report())


def test_render_evaluation() -> None:
    evaluation = WritingEvaluation(
        exam="Cambridge B2 First — Writing",
        word_count=120,
        word_limit="140-190 words",
        within_word_limit=False,
        criteria=(CriterionResult("content", "Contenido", 3, 5, "Falta el tercer punto."),),
        final_score=3.0,
        max_final_score=20.0,
        summary="Buen intento.",
        improvements=("Añade una conclusión.",),
    )

    text = render_evaluation(evaluation)

    assert "**Nota: 3/20**" in text
    assert "120 palabras (requerido: 140-190 words) ⚠ fuera del límite" in text
    assert "- **Contenido: 3/5** — Falta el tercer punto." in text
    assert "- Añade una conclusión." in text
