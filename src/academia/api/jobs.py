"""Background jobs for the slow things (reports, corrections, exams...).

Un "job" es una tarea que tarda demasiado para una petición HTTP normal: la
API responde al momento con un id, la tarea corre en otro hilo, y la web
pregunta cada poco "¿cómo va el job X?" para enseñar el progreso.

Usamos un solo hilo trabajador porque Ollama atiende las peticiones de una
en una: así los jobs hacen cola en orden en vez de pelearse por la CPU.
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


@dataclass
class Job:
    id: str
    status: str = "queued"  # queued -> running -> done | error
    progress: float = 0.0
    message: str = "En la cola..."
    result: Any = None
    error: str | None = None
    lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def snapshot(self) -> dict[str, Any]:
        with self.lock:
            return {
                "id": self.id,
                "status": self.status,
                "progress": self.progress,
                "message": self.message,
                "result": self.result,
                "error": self.error,
            }


class JobManager:
    def __init__(self, workers: int = 1) -> None:
        self._executor = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="job")
        self._jobs: dict[str, Job] = {}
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

    def _run(self, job: Job, task: Task) -> None:
        def report(progress: float, message: str) -> None:
            with job.lock:
                job.progress = max(0.0, min(1.0, progress))
                job.message = message

        with job.lock:
            job.status = "running"
            job.message = "Empezando..."
        try:
            result = task(report)
        except Exception as error:  # noqa: BLE001
            # Cualquier fallo se guarda en el job para que la web lo enseñe.
            traceback.print_exc()
            with job.lock:
                job.status = "error"
                job.error = f"{type(error).__name__}: {error}"
            return
        with job.lock:
            job.status = "done"
            job.progress = 1.0
            job.result = result

    def shutdown(self) -> None:
        self._executor.shutdown(wait=False, cancel_futures=True)
