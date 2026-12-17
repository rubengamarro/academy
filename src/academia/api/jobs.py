"""Background jobs for the slow things (reports, corrections, exams...).

Un "job" es una tarea que tarda demasiado para una petición HTTP normal: la
API responde al momento con un id, la tarea corre en otro hilo, y la web
pregunta cada poco "¿cómo va el job X?" para enseñar el progreso.

Usamos un solo hilo trabajador porque Ollama atiende las peticiones de una
en una: así los jobs hacen cola en orden en vez de pelearse por la CPU. Para
que la cola no sea una caja negra, cada job dice cuántos tiene delante, y los
que ya no hacen falta (el alumno se fue de la página) se pueden cancelar.
"""

import threading
import traceback
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any

# La tarea recibe una función para informar: report(0.5, "Analizando mensaje 2/4...").
Report = Callable[[float, str], None]
Task = Callable[[Report], Any]

ACTIVE = ("queued", "running")


class JobCancelled(Exception):
    """Raised inside a task (at its next `report`) when someone cancelled the job."""


@dataclass
class Job:
    id: str
    status: str = "queued"  # queued -> running -> done | error | cancelled
    progress: float = 0.0
    message: str = "En la cola..."
    result: Any = None
    error: str | None = None
    cancel_requested: bool = False
    lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def snapshot(self, ahead: int = 0) -> dict[str, Any]:
        with self.lock:
            return {
                "id": self.id,
                "status": self.status,
                "progress": self.progress,
                "message": self.message,
                "result": self.result,
                "error": self.error,
                "ahead": ahead,  # tareas que van antes en la cola
            }


class JobManager:
    def __init__(self, workers: int = 1) -> None:
        self._executor = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="job")
        self._jobs: dict[str, Job] = {}  # en orden de llegada (los dict guardan el orden)
        self._lock = threading.Lock()

    def submit(self, task: Task) -> Job:
        job = Job(id=uuid.uuid4().hex[:12])
        with self._lock:
            self._jobs[job.id] = job
        self._executor.submit(self._run, job, task)
        return job

    def get(self, job_id: str) -> Job | None:
        with self._lock:
            return self._jobs.get(job_id)

    def snapshot(self, job_id: str) -> dict[str, Any] | None:
        """The job's state plus how many active jobs are ahead of it in the queue."""
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return None
            ahead = 0
            for other in self._jobs.values():
                if other is job:
                    break
                ahead += other.status in ACTIVE
        return job.snapshot(ahead if job.status == "queued" else 0)

    def cancel(self, job_id: str) -> bool:
        """Cancel a queued job, or ask a running one to stop at its next progress report."""
        job = self.get(job_id)
        if job is None:
            return False
        with job.lock:
            if job.status not in ACTIVE:
                return False
            job.cancel_requested = True
            if job.status == "queued":
                job.status = "cancelled"
                job.message = "Cancelado"
        return True

    def _run(self, job: Job, task: Task) -> None:
        def report(progress: float, message: str) -> None:
            with job.lock:
                if job.cancel_requested:
                    raise JobCancelled
                job.progress = max(0.0, min(1.0, progress))
                job.message = message

        with job.lock:
            if job.status == "cancelled":
                return  # lo cancelaron mientras esperaba: ni empieza
            job.status = "running"
            job.message = "Empezando..."
        try:
            result = task(report)
        except JobCancelled:
            with job.lock:
                job.status = "cancelled"
                job.message = "Cancelado"
            return
        except Exception as error:  # noqa: BLE001
            # Cualquier fallo se guarda en el job para que la web lo enseñe.
            traceback.print_exc()
            with job.lock:
                job.status = "error"
                job.error = _friendly_error(error)
            return
        with job.lock:
            if job.cancel_requested:
                # La llamada al modelo no se puede cortar a medias: si terminó después
                # de cancelar, tiramos el resultado (nadie lo espera ya).
                job.status = "cancelled"
                job.message = "Cancelado"
                return
            job.status = "done"
            job.progress = 1.0
            job.result = result

    def shutdown(self) -> None:
        self._executor.shutdown(wait=False, cancel_futures=True)


def _friendly_error(error: Exception) -> str:
    """A message the student can understand (the technical detail stays in the logs)."""
    name = type(error).__name__
    if name == "APITimeoutError":
        return "El modelo ha tardado demasiado en responder. Inténtalo de nuevo en un momento."
    if name == "APIConnectionError":
        return "No puedo hablar con el modelo. ¿Está Ollama encendido? (docker compose up -d)"
    if name == "AuthenticationError":
        return "La clave de la API no es válida. Revisa LLM_API_KEY en el .env."
    return f"{name}: {error}"
