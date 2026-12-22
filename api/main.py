import logging
import os
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from starlette.exceptions import HTTPException

import sqlite3
from functools import cache

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.sqlite import SqliteSaver

from . import assistant, catalogue, officer, requests, sessions
from .agent import build_graph
from .database import open_database
from .search import Search

READ_ONLY = {"GET", "HEAD"}
# Everything the page loads comes from this site: no inline scripts or styles, no other origins, no framing.
SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
                               "font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; "
                               "form-action 'self'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()",
    "Cross-Origin-Opener-Policy": "same-origin",
}
BODY_LIMIT = 32 * 1024
log = logging.getLogger("sahulat")


class RateLimiter:
    """Counts tries per key over the last minute."""

    # shortcut: kept in memory per process, so it resets on restart; use Redis if there is more than one process.
    def __init__(self):
        self.hits = defaultdict(deque)

    def allow(self, key, limit, window=60):
        now = time.monotonic()
        hits = self.hits[key]
        while hits and hits[0] <= now - window:
            hits.popleft()
        if len(hits) >= limit:
            return False
        hits.append(now)
        return True


def error(status, message):
    return JSONResponse({"error": message}, status_code=status)


def same_origin(request):
    origin = request.headers.get("origin")
    return bool(origin) and urlsplit(origin).netloc == request.headers.get("host")


def model_from_env():
    """The chat model named in .env. The key stays on the server and is never sent to the browser."""
    if not os.environ.get("LLM_API_KEY"):
        return None
    from langchain_openai import ChatOpenAI

    return ChatOpenAI(
        model=os.environ["LLM_MODEL"], base_url=os.environ["LLM_BASE_URL"], api_key=os.environ["LLM_API_KEY"],
        timeout=30, max_retries=1, max_tokens=1200,
    )


def create_app(db=None, secure_cookies=None, llm=None, checkpointer=None):
    owns_db = db is None
    path = os.environ.get("DATABASE_PATH", "data/sahulat.db")

    @asynccontextmanager
    async def lifespan(app):
        yield
        if owns_db:
            app.state.db.close()

    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    app.state.db = db or open_database(path)
    app.state.secure_cookies = os.environ.get("APP_ENV") == "production" if secure_cookies is None else secure_cookies
    app.state.limiter = RateLimiter()
    llm = llm or model_from_env()
    if checkpointer is None:
        checkpointer = SqliteSaver(sqlite3.connect(path, check_same_thread=False)) if owns_db else InMemorySaver()

    @cache
    def agent():
        # Built on the first question, because loading the search model takes a few seconds.
        return build_graph(llm, Search(app.state.db), app.state.db, checkpointer)

    app.state.agent = agent if llm else None

    @app.middleware("http")
    async def guard(request: Request, call_next):
        if not app.state.limiter.allow(f"all:{request.client.host}", 300):
            return error(429, "Too many tries. Wait a minute, then try again.")
        # Another website must not be able to change anything using a visitor's session.
        if request.method not in READ_ONLY and not same_origin(request):
            return error(403, "This request came from another website.")
        length = request.headers.get("content-length")
        if "transfer-encoding" in request.headers or (length and not length.isdigit()) or int(length or 0) > BODY_LIMIT:
            return error(413, "This request could not be read. Check what you entered.")
        response = await call_next(request)
        response.headers.update(SECURITY_HEADERS)
        # Built files have a hash in their name, so they never change; everything else may hold someone's data.
        immutable = request.url.path.startswith("/assets/") and response.status_code == 200
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable" if immutable else "no-store"
        return response

    @app.exception_handler(HTTPException)
    async def http_error(request, exc):
        if exc.status_code == 401:
            return error(401, "Sign in to use the assistant.")
        if exc.status_code == 403:
            return error(403, "Your account cannot do this.")
        if exc.status_code == 409:
            return error(409, "This request has already moved on, so it cannot be changed here.")
        if exc.status_code == 404:
            return error(404, "There is nothing at this address.")
        if exc.status_code == 429:
            return error(429, "Too many tries. Wait a minute, then try again.")
        return error(exc.status_code, "This request could not be read. Check what you entered.")

    @app.exception_handler(RequestValidationError)
    async def invalid_input(request, exc):
        return error(400, "This request could not be read. Check what you entered.")

    @app.exception_handler(Exception)
    async def server_error(request, exc):
        log.exception("Request failed")
        return error(500, "Something went wrong on our side. Try again.")

    app.include_router(sessions.router)
    app.include_router(catalogue.router)
    app.include_router(assistant.router)
    app.include_router(requests.router)
    app.include_router(officer.router)

    site = Path(os.environ.get("SITE_DIR", "dist")).resolve()
    if (site / "index.html").is_file():
        # Production: the API also serves the built pages, so the site and API share one origin.
        @app.get("/{path:path}", include_in_schema=False)
        async def page(path: str):
            if path == "api" or path.startswith("api/"):
                raise HTTPException(404)
            file = (site / path).resolve()
            if path and file.is_relative_to(site) and file.is_file():
                return FileResponse(file)
            return FileResponse(site / "index.html")  # The React router decides what to show.

    return app
