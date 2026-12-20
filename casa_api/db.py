"""Acceso a SQLite en modo solo lectura."""
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from fastapi import HTTPException


@contextmanager
def solo_lectura(ruta: Path):
    """Abre la base de datos sin posibilidad de escribir (mode=ro)."""
    if not ruta.exists():
        raise HTTPException(503, "Todavía no hay datos")
    con = sqlite3.connect(f"file:{ruta}?mode=ro", uri=True, timeout=10)
    con.row_factory = sqlite3.Row
    try:
        yield con
    finally:
        con.close()
