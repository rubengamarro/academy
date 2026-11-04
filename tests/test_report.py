"""Tests for the end-of-session report."""

from datetime import datetime
from pathlib import Path

from academia.agents.analyst import Feedback, LanguageError
from academia.report import MessageAnalysis, SessionReport, render_markdown, save_report


def make_report() -> SessionReport:
    go = LanguageError("go", "went", "Usa el pasado.", "grammar")
    were = LanguageError("were", "was", "Water es singular.", "grammar")
    days = LanguageError("every days", "every day", "Every va con singular.", "vocabulary")
    return SessionReport(
        language="English",
        level="B1",
        started_at=datetime(2026, 11, 4, 10, 0),
        finished_at=datetime(2026, 11, 4, 10, 12),
        analyses=(
            MessageAnalysis("Yesterday I go and the water were cold.", (go, were)),
            MessageAnalysis("I eat it every days.", (days,)),
            MessageAnalysis("I'm fine.", ()),
            MessageAnalysis("???", (), failed=True),
        ),
        feedback=Feedback("Buen trabajo.", ("Frases claras",), ("Repasa el pasado simple",)),
    )


def test_counts_and_categories() -> None:
    report = make_report()

    assert report.total_messages == 4
    assert len(report.errors) == 3
    assert report.errors_by_category == {"grammar": 2, "vocabulary": 1}


def test_markdown_contains_the_key_parts() -> None:
    text = render_markdown(make_report())

    assert "# Informe de sesión — English (B1)" in text
    assert "12 min · 4 mensajes · 3 errores" in text
    assert "Buen trabajo." in text
    assert "- Frases claras" in text
    assert "- Gramática: 2" in text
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
