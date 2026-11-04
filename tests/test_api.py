"""Tests for the web API with FastAPI's TestClient and a temporary database."""

from collections.abc import Iterator
from pathlib import Path

import pytest

pytest.importorskip("fastapi")  # la API es opcional: pip install -e ".[api]"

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


def test_course_validation(client: TestClient) -> None:
    ana = new_profile(client)

    bad_language = client.post(f"/api/profiles/{ana}/courses", json={"language": "klingon"})
    bad_level = client.post(f"/api/profiles/{ana}/courses", json={"language": "en", "level": "Z9"})

    assert bad_language.status_code == 422 and bad_level.status_code == 422
    assert client.get(f"/api/profiles/{ana}/courses/fr/dashboard").status_code == 404
    assert client.get(f"/api/profiles/{ana}/courses/xx/dashboard").status_code == 400
