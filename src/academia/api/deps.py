"""Dependencies: small functions FastAPI calls to give each request what it needs.

Inyección de dependencias: en vez de que cada ruta abra la base de datos,
declara un parámetro `store: StoreDep` y FastAPI le da una (y la cierra al
terminar la petición). En los tests se puede cambiar por otra.
"""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request

from academia.config import Settings
from academia.db import Database
from academia.game_store import GameStore


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_store(request: Request) -> Iterator[GameStore]:
    # Una conexión por petición: SQLite no deja compartir conexiones entre hilos.
    with Database(get_settings(request).db_path) as db:
        yield GameStore(db)


# Alias para las rutas: `store: StoreDep` = "dame un GameStore usando get_store".
SettingsDep = Annotated[Settings, Depends(get_settings)]
StoreDep = Annotated[GameStore, Depends(get_store)]
