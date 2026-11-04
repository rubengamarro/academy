"""Tests for the skill library, and checks that the real skills in `skills/` load."""

from pathlib import Path

import pytest

from academia.rubric import exam_skill_names, load_rubric
from academia.skills import SkillLibrary, SkillNotFoundError, parse_skill_file
from academia.taxonomy import load_error_taxonomy


def write_skill(root: Path, folder: str, name: str, description: str, body: str) -> None:
    skill_dir = root / folder
    skill_dir.mkdir(parents=True)
    text = f"---\nname: {name}\ndescription: {description}\n---\n{body}\n"
    (skill_dir / "SKILL.md").write_text(text, encoding="utf-8")


def test_parse_skill_file_splits_frontmatter_and_body() -> None:
    fields, body = parse_skill_file("---\nname: demo\ndescription: A: B\n---\n# Title\nText")

    assert fields == {"name": "demo", "description": "A: B"}
    assert body == "# Title\nText"


@pytest.mark.parametrize("text", ["no frontmatter", "---\nname: demo\n"])
def test_parse_skill_file_rejects_bad_files(text: str) -> None:
    with pytest.raises(ValueError):
        parse_skill_file(text)


def test_library_lists_and_loads_skills(tmp_path: Path) -> None:
    write_skill(tmp_path, "b", "beta", "Second skill.", "Beta instructions.")
    write_skill(tmp_path, "a", "alpha", "First skill.", "Alpha instructions.")
    (tmp_path / "a" / "data.txt").write_text("some data", encoding="utf-8")
    library = SkillLibrary(tmp_path)

    assert [(s.name, s.description) for s in library.catalogue()] == [
        ("alpha", "First skill."),
        ("beta", "Second skill."),
    ]
    assert library.instructions("beta") == "Beta instructions."
    assert library.resource("alpha", "data.txt") == "some data"


def test_unknown_skill_raises(tmp_path: Path) -> None:
    with pytest.raises(SkillNotFoundError):
        SkillLibrary(tmp_path).get("missing")


# --- Las skills reales del proyecto -------------------------------------------------


def test_real_error_taxonomy_loads() -> None:
    taxonomy = load_error_taxonomy()

    assert "other" in taxonomy.codes
    assert taxonomy.labels["verb_tense"] == "Tiempo verbal"
    assert taxonomy.normalize("VERB_TENSE") == "verb_tense"
    assert taxonomy.normalize("made-up") == "other"


def test_every_real_exam_skill_has_a_valid_rubric() -> None:
    names = exam_skill_names()

    assert {
        "exam-b2-first-writing",
        "exam-c1-advanced-writing",
        "exam-ielts-writing-task2",
    } <= set(names)
    for name in names:
        rubric = load_rubric(name)
        assert len(rubric.criteria) == 4
        assert all(criterion.bands for criterion in rubric.criteria)
