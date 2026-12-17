"""Tests for the analyst eval (scoring is pure code: no model needed)."""

from pathlib import Path

from academia.agents.analyst import LanguageError
from academia.evaluation import EvalCase, ExpectedError, load_suite, matches, score, to_markdown
from academia.taxonomy import load_error_taxonomy

SUITE = Path(__file__).resolve().parent.parent / "evals" / "analyst.toml"


def found(original: str, category: str = "verb_tense") -> LanguageError:
    return LanguageError(original, "x", "", category)


def test_match_accepts_more_or_fewer_words() -> None:
    expected = ExpectedError("is teacher", "article")

    assert matches(expected, found("teacher"))
    assert matches(expected, found("She is teacher"))
    assert not matches(expected, found("school"))


def test_score_counts_recall_precision_and_category() -> None:
    cases = (
        EvalCase("Yesterday I go.", (ExpectedError("go", "verb_tense"),)),
        EvalCase("She like it.", (ExpectedError("like", "subject_verb_agreement"),)),
        EvalCase("All good here.", ()),
        EvalCase("I has a dog.", (ExpectedError("has", "subject_verb_agreement"),)),
    )
    predictions = [
        [found("go")],  # bien, categoría bien
        [found("like", "verb_tense")],  # encontrado, categoría mal
        [found("good")],  # falso positivo
        None,  # el analista falló
    ]

    result = score(cases, predictions)

    assert (result.detected, result.expected) == (2, 3)
    assert (result.correct_reports, result.reported) == (2, 3)
    assert result.right_category == 1 and result.failed_cases == 1
    report = to_markdown(result, "Eval", {"Modelo": "fake"})
    assert "67% (2/3)" in report and 'Marcó de más "good"' in report


def test_suite_is_balanced_and_uses_real_categories() -> None:
    suite = load_suite(SUITE)
    codes = set(load_error_taxonomy().codes)

    with_errors = [case for case in suite.cases if case.errors]
    assert len(with_errors) >= 20 and len(suite.cases) - len(with_errors) >= 10
    for case in with_errors:
        for error in case.errors:
            assert error.category in codes, error
            assert error.wrong.lower() in case.text.lower(), error
