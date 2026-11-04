"""Tests for the web API with FastAPI's TestClient and a temporary database."""

from collections.abc import Iterator
from pathlib import Path

import pytest

pytest.importorskip("fastapi")  # la API es opcional: pip install -e ".[api]"

from fakes import ScriptedAgentLLM, text_block, tool_use_block  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from academia.api.app import create_app  # noqa: E402
from academia.config import Settings  # noqa: E402


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    settings = Settings("http://localhost:11434", "ollama", "qwen3:8b", str(tmp_path / "test.db"))
    with TestClient(create_app(settings)) as test_client:
        yield test_client


def new_profile(client: TestClient, name: str = "Ana") -> int:
    response = client.post("/api/profiles", json={"name": name, "avatar": "fox-orange"})
    assert response.status_code == 201
    return int(response.json()["id"])


def test_health(client: TestClient) -> None:
    assert client.get("/api/health").json() == {"status": "ok", "llm_model": "qwen3:8b"}


def test_languages_include_mascots(client: TestClient) -> None:
    languages = {item["code"]: item for item in client.get("/api/languages").json()}

    assert languages["en"]["mascot"] == "bulldog"
    assert languages["ca"]["mascot"] == "donkey"
    assert languages["en"]["exam_skills"] and not languages["fr"]["exam_skills"]


def test_create_and_list_profiles(client: TestClient) -> None:
    ana = new_profile(client, "Ana")
    new_profile(client, "Luis")

    profiles = client.get("/api/profiles").json()

    assert [p["name"] for p in profiles] == ["Ana", "Luis"]
    assert client.get(f"/api/profiles/{ana}").json()["courses"] == []


def test_profile_validation(client: TestClient) -> None:
    assert client.post("/api/profiles", json={"name": "", "avatar": "x"}).status_code == 422
    assert client.get("/api/profiles/999").status_code == 404


def test_start_course_and_dashboard(client: TestClient) -> None:
    ana = new_profile(client)

    started = client.post(
        f"/api/profiles/{ana}/courses", json={"language": "English", "level": "B2"}
    )
    dashboard = client.get(f"/api/profiles/{ana}/courses/en/dashboard").json()

    assert started.status_code == 201 and started.json()["language"] == "en"
    assert dashboard["language"]["mascot_name"] == "Winston"
    assert dashboard["cefr_level"] == "B2"
    assert dashboard["level"] == {"level": 1, "xp_into_level": 0, "xp_for_next": 100, "progress": 0}
    assert dashboard["streak"] == 0 and dashboard["daily_goal_xp"] == 50
    assert all(a["unlocked_at"] is None for a in dashboard["achievements"])


def test_tutor_uses_tools_and_returns_buttons(client: TestClient) -> None:
    ana = new_profile(client)
    client.post(f"/api/profiles/{ana}/courses", json={"language": "en"})
    llm = ScriptedAgentLLM(
        [tool_use_block("get_progress", "c1")],
        [
            tool_use_block(
                "open_activity", "c2", section="practice", label="¡A practicar!", focus="article"
            )
        ],
        [text_block("Te recomiendo los artículos.")],
    )
    client.app.state.llm = llm  # type: ignore[attr-defined]

    response = client.post(f"/api/tutor/{ana}/en/messages", json={"message": "¿Qué hago?"})

    assert response.status_code == 200
    assert response.json() == {
        "reply": "Te recomiendo los artículos.",
        "actions": [{"section": "practice", "label": "¡A practicar!", "focus": "article"}],
        "tools_used": ["get_progress", "open_activity"],
    }
    assert "Félix" in llm.requests[0]["system"]
    assert {tool["name"] for tool in llm.requests[0]["tools"]} == {
        "get_progress",
        "open_activity",
        "list_exams",
    }


def test_tutor_remembers_until_reset(client: TestClient) -> None:
    ana = new_profile(client)
    client.post(f"/api/profiles/{ana}/courses", json={"language": "fr"})
    llm = ScriptedAgentLLM([text_block("Uno")], [text_block("Dos")], [text_block("Tres")])
    client.app.state.llm = llm  # type: ignore[attr-defined]

    client.post(f"/api/tutor/{ana}/fr/messages", json={"message": "a"})
    client.post(f"/api/tutor/{ana}/fr/messages", json={"message": "b"})
    assert len(llm.requests[1]["messages"]) == 3  # a, Uno, b
    assert client.delete(f"/api/tutor/{ana}/fr").status_code == 204
    client.post(f"/api/tutor/{ana}/fr/messages", json={"message": "c"})

    assert len(llm.requests[2]["messages"]) == 1
    # El francés no tiene exámenes oficiales: Félix no recibe list_exams.
    assert "list_exams" not in {tool["name"] for tool in llm.requests[2]["tools"]}


def test_tutor_needs_a_course(client: TestClient) -> None:
    ana = new_profile(client)

    response = client.post(f"/api/tutor/{ana}/en/messages", json={"message": "hola"})

    assert response.status_code == 404


def test_course_validation(client: TestClient) -> None:
    ana = new_profile(client)

    bad_language = client.post(f"/api/profiles/{ana}/courses", json={"language": "klingon"})
    bad_level = client.post(f"/api/profiles/{ana}/courses", json={"language": "en", "level": "Z9"})

    assert bad_language.status_code == 422 and bad_level.status_code == 422
    assert client.get(f"/api/profiles/{ana}/courses/fr/dashboard").status_code == 404
    assert client.get(f"/api/profiles/{ana}/courses/xx/dashboard").status_code == 400
