"""Eval of the analyst: compare what it finds with mistakes labelled by hand.

Un *eval* es un examen para el agente: frases cuya respuesta correcta ya conocemos.
Así, al cambiar un prompt o un modelo, sabemos con números si mejora o empeora:

- recall (exhaustividad): de los errores reales, cuántos encuentra;
- precisión: de lo que marca, cuánto era un error de verdad;
- acierto de categoría: de los errores encontrados, cuántos clasifica bien.
"""

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from academia.agents.analyst import LanguageError

WORD = re.compile(r"[\w']+")


@dataclass(frozen=True)
class ExpectedError:
    wrong: str
    category: str


@dataclass(frozen=True)
class EvalCase:
    text: str
    errors: tuple[ExpectedError, ...]


@dataclass(frozen=True)
class EvalSuite:
    language: str
    level: str
    native_language: str
    cases: tuple[EvalCase, ...]


@dataclass
class CaseResult:
    case: EvalCase
    found: list[LanguageError] | None  # None = el analista falló en ese lote
    missed: list[ExpectedError] = field(default_factory=list)
    false_positives: list[LanguageError] = field(default_factory=list)


@dataclass
class EvalScore:
    expected: int = 0  # errores reales en total
    detected: int = 0  # errores reales encontrados
    right_category: int = 0  # de los encontrados, con la categoría correcta
    reported: int = 0  # errores que marcó el analista
    correct_reports: int = 0  # de los marcados, cuántos eran errores reales
    failed_cases: int = 0
    results: list[CaseResult] = field(default_factory=list)

    @property
    def recall(self) -> float:
        return self.detected / self.expected if self.expected else 1.0

    @property
    def precision(self) -> float:
        return self.correct_reports / self.reported if self.reported else 1.0

    @property
    def category_accuracy(self) -> float:
        return self.right_category / self.detected if self.detected else 0.0


def load_suite(path: str | Path) -> EvalSuite:
    data = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    cases = tuple(
        EvalCase(
            text=item["text"],
            errors=tuple(ExpectedError(e["wrong"], e["category"]) for e in item.get("errors", [])),
        )
        for item in data["cases"]
    )
    return EvalSuite(
        language=data.get("language", "English"),
        level=data.get("level", "B1"),
        native_language=data.get("native_language", "Spanish"),
        cases=cases,
    )


def _words(text: str) -> str:
    return " ".join(WORD.findall(text.lower()))


def matches(expected: ExpectedError, found: LanguageError) -> bool:
    """The analyst pointed at the same words (one contains the other)."""
    a, b = _words(expected.wrong), _words(found.original)
    return bool(a and b) and (a in b or b in a)


def score(cases: tuple[EvalCase, ...], predictions: list[list[LanguageError] | None]) -> EvalScore:
    result = EvalScore()
    for case, found in zip(cases, predictions, strict=True):
        item = CaseResult(case, found)
        result.results.append(item)
        result.expected += len(case.errors)
        if found is None:
            result.failed_cases += 1
            item.missed = list(case.errors)
            continue
        for expected in case.errors:
            hits = [error for error in found if matches(expected, error)]
            if not hits:
                item.missed.append(expected)
                continue
            result.detected += 1
            if any(error.category == expected.category for error in hits):
                result.right_category += 1
        result.reported += len(found)
        for error in found:
            if any(matches(expected, error) for expected in case.errors):
                result.correct_reports += 1
            else:
                item.false_positives.append(error)
    return result


def to_markdown(result: EvalScore, title: str, details: dict[str, str]) -> str:
    """A readable report to keep in reports/evals/ and compare between versions."""
    lines = [f"# {title}", ""]
    lines += [f"- **{key}:** {value}" for key, value in details.items()]
    lines += [
        "",
        "| Métrica | Valor |",
        "|---|---|",
        f"| Recall (errores encontrados) | {result.recall:.0%} "
        f"({result.detected}/{result.expected}) |",
        f"| Precisión (marcas correctas) | {result.precision:.0%} "
        f"({result.correct_reports}/{result.reported}) |",
        f"| Acierto de categoría | {result.category_accuracy:.0%} "
        f"({result.right_category}/{result.detected}) |",
        f"| Frases sin respuesta válida | {result.failed_cases} |",
        "",
        "## Fallos",
        "",
    ]
    for item in result.results:
        if item.found is None:
            lines.append(f'- "{item.case.text}": el analista no devolvió un formato válido')
        for missed in item.missed if item.found is not None else []:
            lines.append(
                f'- No encontró "{missed.wrong}" ({missed.category}) en "{item.case.text}"'
            )
        for wrong in item.false_positives:
            lines.append(
                f'- Marcó de más "{wrong.original}" -> "{wrong.correction}" en "{item.case.text}"'
            )
    if lines[-1] == "":
        lines.append("Ninguno 🎉")
    return "\n".join(lines) + "\n"
