"""Deletes the demo database and builds a fresh one. Stop the server first: `uv run python -m api.reset_demo`."""

import os
from pathlib import Path

from .database import open_database

path = os.environ.get("DATABASE_PATH", "data/sahulat.db")
if not path.endswith(".db"):
    raise SystemExit(f'DATABASE_PATH must end in .db, but it is "{path}".')
for suffix in ("", "-journal", "-wal", "-shm"):
    Path(path + suffix).unlink(missing_ok=True)
open_database(path).close()
print(f"Demo data reset in {path}")
