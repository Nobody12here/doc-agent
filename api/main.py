import logging
import os
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from . import catalogue, sessions
from .database import open_database

READ_ONLY = {"GET", "HEAD"}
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


def create_app(db=None, secure_cookies=None):
    owns_db = db is None

    @asynccontextmanager
    async def lifespan(app):
        yield
        if owns_db:
            app.state.db.close()

    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    app.state.db = db or open_database(os.environ.get("DATABASE_PATH", "data/sahulat.db"))
    app.state.secure_cookies = os.environ.get("APP_ENV") == "production" if secure_cookies is None else secure_cookies
    app.state.limiter = RateLimiter()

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
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(HTTPException)
    async def http_error(request, exc):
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
    return app
