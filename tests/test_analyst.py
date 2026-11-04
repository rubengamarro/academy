"""Tests for the analyst subagent using a fake model (no Ollama needed)."""

from fakes import FakeLLM

from academia.agents.analyst import AnalystAgent, LanguageError
from academia.taxonomy import ErrorCategory, ErrorTaxonomy


def error_item(original: str, correction: str, category: str = "verb_tense") -> dict[str, str]:
    return {
        "original": original,
        "correction": correction,
        "explanation": "Explicación.",
        "category": category,
    }


def test_analyze_returns_parsed_errors() -> None:
    llm = FakeLLM(tool_results=[{"errors": [error_item("go", "went")]}])

    errors = AnalystAgent(llm).analyze("Yesterday I go to the beach.")

    assert errors == [LanguageError("go", "went", "Explicación.", "verb_tense")]


def test_categories_come_from_the_taxonomy_skill() -> None:
    taxonomy = ErrorTaxonomy(
        instructions="Classify carefully.",
        categories=(
            ErrorCategory("tense", "Tiempo", "Wrong tense.", ("I go -> I went",)),
            ErrorCategory("other", "Otros", "Anything else.", ()),
        ),
    )
    llm = FakeLLM(tool_results=[{"errors": [error_item("go", "went", category="tense")]}])

    errors = AnalystAgent(llm, taxonomy=taxonomy).analyze("I go")

    _, tool, system = llm.tool_calls[0]
    category_schema = tool["input_schema"]["properties"]["errors"]["items"]["properties"]
    assert category_schema["category"]["enum"] == ["tense", "other"]
    assert "Classify carefully." in system and "I go -> I went" in system
    assert errors[0].category == "tense"


def test_analyze_forces_the_report_errors_tool_and_sends_context() -> None:
    llm = FakeLLM(tool_results=[{"errors": []}])
    analyst = AnalystAgent(llm, language="French", level="A2", native_language="Spanish")

    analyst.analyze("Je suis allé", tutor_context="Qu'as-tu fait hier ?")

    messages, tool, system = llm.tool_calls[0]
    assert tool["name"] == "report_errors"
    assert "French" in system and "A2" in system and "Spanish" in system
    assert "Qu'as-tu fait hier ?" in str(messages[0]["content"])
    assert "Je suis allé" in str(messages[0]["content"])


def test_malformed_items_are_skipped() -> None:
    llm = FakeLLM(
        tool_results=[
            {
                "errors": [
                    "not a dict",
                    {"original": "", "correction": "x"},  # falta el original
                    error_item("same", "same"),  # no es un error de verdad
                    error_item("every days", "every day"),
                ]
            }
        ]
    )

    errors = AnalystAgent(llm).analyze("I eat it every days.")

    assert [e.original for e in errors] == ["every days"]


def test_message_marked_correct_ignores_listed_errors() -> None:
    llm = FakeLLM(
        tool_results=[{"message_is_correct": True, "errors": [error_item("cook", "make")]}]
    )

    assert AnalystAgent(llm).analyze("I will cook pasta.") == []


def test_unknown_category_becomes_other() -> None:
    llm = FakeLLM(tool_results=[{"errors": [error_item("a", "b", category="Pronunciation")]}])

    errors = AnalystAgent(llm).analyze("a")

    assert errors[0].category == "other"


def test_missing_errors_key_means_no_errors() -> None:
    llm = FakeLLM(tool_results=[{}])

    assert AnalystAgent(llm).analyze("Hello.") == []


def test_give_feedback_uses_the_feedback_tool() -> None:
    llm = FakeLLM(
        tool_results=[{"summary": "Muy bien.", "strengths": ["Fluidez", ""], "tips": "not a list"}]
    )
    mistakes = [LanguageError("go", "went", "Pasado.", "grammar")]

    feedback = AnalystAgent(llm).give_feedback(["Yesterday I go."], mistakes)

    messages, tool, _ = llm.tool_calls[0]
    assert tool["name"] == "give_feedback"
    assert "go -> went" in str(messages[0]["content"])
    assert feedback.summary == "Muy bien."
    assert feedback.strengths == ("Fluidez",)
    assert feedback.tips == ()
