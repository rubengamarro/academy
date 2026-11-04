"""Progress overview: turns what the database knows into a readable summary."""

from academia.db import Progress


def render_progress(progress: Progress, labels: dict[str, str]) -> str:
    """Markdown summary of sessions, frequent errors, grammar practice and writings."""
    total_errors = sum(progress.errors_by_category.values())
    lines = [
        f"# Tu progreso — {progress.language}",
        "",
        f"{progress.sessions} sesiones de conversación · {progress.messages} mensajes · "
        f"{total_errors} errores",
    ]

    lines += ["", "## Errores más frecuentes", ""]
    if progress.errors_by_category:
        lines += [
            f"- {labels.get(category, category)}: {count}"
            for category, count in progress.errors_by_category.items()
        ]
    else:
        lines.append("- Aún no hay errores guardados. Usa `scripts/chat.py`.")

    lines += ["", "## Ejercicios de gramática", ""]
    if progress.grammar_by_category:
        for category, (correct, total) in progress.grammar_by_category.items():
            percent = round(100 * correct / total)
            lines.append(f"- {labels.get(category, category)}: {correct}/{total} ({percent} %)")
    else:
        lines.append("- Aún no has hecho ejercicios. Usa `scripts/grammar.py`.")

    lines += ["", "## Últimas correcciones de writing", ""]
    if progress.evaluations:
        lines += [
            f"- {e.created_at:%d/%m/%Y} · {e.exam}: {e.final_score:g}/{e.max_final_score:g}"
            for e in progress.evaluations
        ]
    else:
        lines.append("- Aún no has corregido ningún writing. Usa `scripts/evaluate_writing.py`.")
    return "\n".join(lines) + "\n"
