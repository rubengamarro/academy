"""Ask how a background job is going (the web polls this every second or so)."""

from typing import Any

from fastapi import APIRouter, HTTPException, Request

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


@router.get("/{job_id}")
def get_job(job_id: str, request: Request) -> dict[str, Any]:
    snapshot = request.app.state.jobs.snapshot(job_id)
    if snapshot is None:
        raise HTTPException(404, "Unknown job")
    return snapshot


@router.delete("/{job_id}")
def cancel_job(job_id: str, request: Request) -> dict[str, bool]:
    """The student no longer needs it (left the page): free the queue for the next job."""
    if request.app.state.jobs.get(job_id) is None:
        raise HTTPException(404, "Unknown job")
    return {"cancelled": request.app.state.jobs.cancel(job_id)}
