"""Free writing correction: find each mistake AND where it is in the text.

Partimos el texto en frases numeradas y el analista las revisa por lotes (varias en
cada llamada, y cada error dice en qué frase está). Luego buscamos cada error dentro
de su frase para saber su posición exacta en el texto completo: así la web puede
subrayarlo justo donde está.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from academia.agents.analyst import AnalystAgent, Feedback, LanguageError
from academia.report import MessageAnalysis, SessionReport

MAX_SENTENCES = 20  # en CPU cada frase tarda; ponemos un límite razonable

# Una "frase": texto hasta un punto, interrogación, exclamación o salto de línea.
SENTENCE = re.compile(r"[^.!?\n]+[.!?]*")


@dataclass(frozen=True)
class Sentence:
    text: str
    start: int  # posición en el texto completo


@dataclass(frozen=True)
class LocatedError:
    error: LanguageError
    sentence: int  # índice de la frase en la que está
    start: int  # -1 si no se encontró en el texto (se lista, pero no se subraya)
    end: int


@dataclass(frozen=True)
class FreeCorrection:
    text: str
    sentences: list[Sentence]
    errors: list[LocatedError]
    feedback: Feedback | None
    truncated: bool  # True si el texto tenía más frases de las que analizamos


def split_sentences(text: str) -> list[Sentence]:
    sentences = []
    for match in SENTENCE.finditer(text):
        raw = match.group()
        stripped = raw.strip()
        if len(stripped) < 2:
            continue
        sentences.append(Sentence(stripped, match.start() + raw.index(stripped)))
    return sentences


def locate(sentence: Sentence, errors: list[LanguageError], index: int = 0) -> list[LocatedError]:
    """Find where each error's `original` is inside the sentence (case-insensitive)."""
    located = []
    lower = sentence.text.lower()
    search_from = 0
    for error in errors:
        position = lower.find(error.original.lower(), search_from)
        if position == -1:
            position = lower.find(error.original.lower())  # puede venir desordenado
        if position == -1:
            located.append(LocatedError(error, index, -1, -1))
            continue
        start = sentence.start + position
        located.append(LocatedError(error, index, start, start + len(error.original)))
        search_from = position + len(error.original)
    return located


def correct_text(
    analyst: AnalystAgent,
    text: str,
    on_progress: Callable[[int, int], None] | None = None,
) -> FreeCorrection:
    sentences = split_sentences(text)
    analysed = sentences[:MAX_SENTENCES]
    # Las frases van por lotes al analista (varias en cada llamada).
    results = analyst.analyze_all([s.text for s in analysed], on_progress=on_progress)
    located: list[LocatedError] = []
    for index, (sentence, errors) in enumerate(zip(analysed, results, strict=True)):
        # `None` = el modelo no devolvió el formato esperado para ese lote: sin subrayados.
        located += locate(sentence, errors or [], index)

    feedback = None
    if analysed:
        try:
            feedback = analyst.give_feedback(
                [s.text for s in analysed], [item.error for item in located]
            )
        except ValueError:
            feedback = None
    return FreeCorrection(text, analysed, located, feedback, len(sentences) > len(analysed))


def as_session_report(correction: FreeCorrection, language: str, level: str) -> SessionReport:
    """Store a free writing like a session, so its mistakes count as weak points too."""
    by_sentence: dict[int, list[LanguageError]] = {}
    for item in correction.errors:
        by_sentence.setdefault(item.sentence, []).append(item.error)
    now = datetime.now()
    return SessionReport(
        language=language,
        level=level,
        started_at=now,
        finished_at=now,
        analyses=tuple(
            MessageAnalysis(s.text, tuple(by_sentence.get(i, [])))
            for i, s in enumerate(correction.sentences)
        ),
        feedback=correction.feedback,
    )
