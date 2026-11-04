"""Tests for the progress summary."""

from datetime import datetime

from academia.db import EvaluationSummary, Progress
from academia.progress import render_progress


def test_render_progress_with_data() -> None:
    progress = Progress(
        language="English",
        sessions=2,
        messages=9,
        errors_by_category={"verb_tense": 3, "article": 1},
        grammar_by_category={"verb_tense": (4, 5)},
        evaluations=[EvaluationSummary(datetime(2026, 11, 4), "B2 First", 12.0, 20.0)],
    )

    text = render_progress(progress, {"verb_tense": "Tiempo verbal"})

    assert "2 sesiones de conversación · 9 mensajes · 4 errores" in text
    assert "- Tiempo verbal: 3" in text
    assert "- article: 1" in text
    assert "- Tiempo verbal: 4/5 (80 %)" in text
    assert "- 04/11/2026 · B2 First: 12/20" in text


def test_render_progress_empty() -> None:
    progress = Progress("English", 0, 0, {}, {}, [])

    text = render_progress(progress, {})

    assert "Aún no hay errores guardados" in text
    assert "Aún no has hecho ejercicios" in text
    assert "Aún no has corregido ningún writing" in text
