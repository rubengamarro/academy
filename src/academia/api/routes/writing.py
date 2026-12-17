"""Writing: free texts with mistakes underlined, and exam tasks graded with a rubric."""

from dataclasses import asdict
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from academia.agents.analyst import AnalystAgent
from academia.agents.examiner import ExaminerAgent
from academia.api.deps import LlmDep, SettingsDep, StoreDep
from academia.api.jobs import JobManager, Report
from academia.api.schemas import XpGainOut
from academia.db import Database
from academia.game_store import GameStore
from academia.languages import get_language
from academia.rubric import load_rubric, load_tasks
from academia.taxonomy import load_error_taxonomy
from academia.writing import as_session_report, correct_text

router = APIRouter(prefix="/api/writing", tags=["writing"])


class FreeIn(BaseModel):
    profile_id: int
    language: str
    text: str = Field(min_length=3, max_length=4000)


class ExamIn(BaseModel):
    profile_id: int
    language: str
    exam: str
    task: str = Field(default="", max_length=3000)
    text: str = Field(min_length=3, max_length=6000)


def _jobs(request: Request) -> JobManager:
    return request.app.state.jobs


@router.get("/exams")
def exams(language: str) -> list[dict[str, Any]]:
    """The exams with an official rubric for this language, with their practice tasks."""
    result = []
    for skill in get_language(language).exam_skills:
        rubric = load_rubric(skill)
        result.append(
            {
                "skill": skill,
                "exam": rubric.exam,
                "word_limit": rubric.word_limit,
                "min_words": rubric.min_words,
                "max_words": rubric.max_words,
                "max_score": rubric.max_final_score,
                "criteria": [c.label for c in rubric.criteria],
                "tasks": [asdict(task) for task in load_tasks(skill)],
            }
        )
    return result


@router.post("/free")
def free(
    data: FreeIn, request: Request, store: StoreDep, settings: SettingsDep, llm: LlmDep
) -> dict[str, str]:
    """Start a job that underlines every mistake in a free text."""
    language = get_language(data.language)
    profile = store.get_profile(data.profile_id)
    course = store.get_course(profile.id, language.code)
    taxonomy = load_error_taxonomy()
    analyst = AnalystAgent(
        llm,
        language=language.name,
        level=course.level,
        native_language=profile.native_language,
        taxonomy=taxonomy,
    )

    def task(report: Report) -> dict[str, Any]:
        def on_progress(done: int, total: int) -> None:
            message = (
                "Escribiendo tus consejos..."
                if done == total
                else f"Leyendo tus frases ({done} de {total} listas)..."
            )
            report(0.05 + 0.8 * done / max(total, 1), message)

        correction = correct_text(analyst, data.text, on_progress)
        report(0.95, "Guardando tu progreso...")
        with Database(settings.db_path) as db:
            db.save_session(as_session_report(correction, language.name, course.level), profile.id)
            gain = GameStore(db).add_xp(profile.id, language.code, "writing_free")
        feedback = correction.feedback
        return {
            "text": correction.text,
            "truncated": correction.truncated,
            "errors": [
                {
                    "start": item.start,
                    "end": item.end,
                    "original": item.error.original,
                    "correction": item.error.correction,
                    "explanation": item.error.explanation,
                    "category": item.error.category,
                    "label": taxonomy.labels.get(item.error.category, item.error.category),
                }
                for item in correction.errors
            ],
            "feedback": (
                {
                    "summary": feedback.summary,
                    "strengths": feedback.strengths,
                    "tips": feedback.tips,
                }
                if feedback
                else None
            ),
            "xp": XpGainOut.of(gain).model_dump(mode="json"),
        }

    return {"job_id": _jobs(request).submit(task).id}


@router.post("/exam")
def exam(
    data: ExamIn, request: Request, store: StoreDep, settings: SettingsDep, llm: LlmDep
) -> dict[str, str]:
    """Start a job that grades a text with an exam rubric (the examiner subagent)."""
    language = get_language(data.language)
    if data.exam not in language.exam_skills:
        raise HTTPException(400, f"{data.exam!r} is not an exam for {language.name}.")
    profile = store.get_profile(data.profile_id)
    store.get_course(profile.id, language.code)
    examiner = ExaminerAgent(llm, profile.native_language)

    def task(report: Report) -> dict[str, Any]:
        report(0.3, "El examinador está leyendo tu texto con la rúbrica...")
        evaluation = examiner.evaluate(data.exam, data.text, data.task)
        report(0.95, "Guardando tu nota...")
        with Database(settings.db_path) as db:
            db.save_evaluation(evaluation, data.text, data.task, profile.id)
            gain = GameStore(db).add_xp(profile.id, language.code, "writing_exam")
        return {
            "exam": evaluation.exam,
            "final_score": evaluation.final_score,
            "max_final_score": evaluation.max_final_score,
            "word_count": evaluation.word_count,
            "word_limit": evaluation.word_limit,
            "within_word_limit": evaluation.within_word_limit,
            "criteria": [asdict(c) for c in evaluation.criteria],
            "summary": evaluation.summary,
            "improvements": list(evaluation.improvements),
            "xp": XpGainOut.of(gain).model_dump(mode="json"),
        }

    return {"job_id": _jobs(request).submit(task).id}
