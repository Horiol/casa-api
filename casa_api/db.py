"""Read-only SQLite access."""
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from fastapi import HTTPException


@contextmanager
def read_only(path: Path):
    """Open the database so that it cannot be written (mode=ro)."""
    if not path.exists():
        raise HTTPException(503, "No data yet")
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=10)
    con.row_factory = sqlite3.Row
    try:
        yield con
    finally:
        con.close()
