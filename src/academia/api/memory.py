"""A tiny thread-safe in-memory store for things that live while the API runs.

Las conversaciones de speaking (y luego los exámenes) viven en memoria: si se
reinicia la API se pierden, pero lo importante (informes, errores, XP) ya se
habrá guardado en SQLite al terminar.
"""

import threading
import uuid
from typing import Generic, TypeVar

T = TypeVar("T")


class MemoryStore(Generic[T]):
    def __init__(self) -> None:
        self._items: dict[str, T] = {}
        self._lock = threading.Lock()

    def add(self, item: T) -> str:
        key = uuid.uuid4().hex[:12]
        with self._lock:
            self._items[key] = item
        return key

    def get(self, key: str) -> T:
        with self._lock:
            if key not in self._items:
                raise KeyError(key)
            return self._items[key]

    def remove(self, key: str) -> None:
        with self._lock:
            self._items.pop(key, None)
