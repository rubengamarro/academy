"""Tests for the central language registry."""

import re

import pytest

from academia.languages import LANGUAGES, UnknownLanguageError, get_language
from academia.rubric import exam_skill_names

VOICE_PATTERN = re.compile(r"^[a-z]{2}_[A-Z]{2}-\w+-(x_low|low|medium|high)$")


@pytest.mark.parametrize("key", ["en", "EN", "English", " english "])
def test_get_language_by_code_or_name(key: str) -> None:
    assert get_language(key).code == "en"


def test_unknown_language() -> None:
    with pytest.raises(UnknownLanguageError):
        get_language("klingon")


def test_every_language_is_complete() -> None:
    codes = [language.code for language in LANGUAGES]
    assert len(codes) == len(set(codes))
    assert {"en", "es", "fr", "de", "it", "pt", "zh", "ca"} == set(codes)
    for language in LANGUAGES:
        assert VOICE_PATTERN.match(language.piper_voice), language.piper_voice
        assert language.mascot and language.mascot_name and language.flag


def test_exam_skills_exist() -> None:
    available = set(exam_skill_names())
    for language in LANGUAGES:
        assert set(language.exam_skills) <= available
