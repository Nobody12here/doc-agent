"""Starts the API: `uv run python -m api`, with `--reload` while developing."""

import os
import sys
from pathlib import Path

import uvicorn

# Values already set in the environment win over .env, which is optional.
env_file = Path(".env")
if env_file.exists():
    for line in env_file.read_text("utf8").splitlines():
        key, sep, value = line.partition("=")
        if sep and not key.strip().startswith("#"):
            os.environ.setdefault(key.strip(), value.strip())

host = os.environ.get("LISTEN_HOST", "127.0.0.1")
port = int(os.environ.get("API_PORT", "3001"))
print(f"Sahulat Agent API on http://{host}:{port}", flush=True)
uvicorn.run(
    "api.main:create_app",
    factory=True,
    host=host,
    port=port,
    reload="--reload" in sys.argv,
    reload_dirs=["api", "knowledge"],
    log_level="warning",
)
