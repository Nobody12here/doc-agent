import hashlib
import secrets
import time

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .passwords import hash_password, password_matches

COOKIE = "session"
LIFETIME_SECONDS = 8 * 60 * 60
# Checked when the username is unknown, so both failures take the same time.
UNKNOWN_USER_HASH = hash_password(secrets.token_hex(16))

router = APIRouter()


def hash_token(token):
    # Only the hash is stored, so a copy of the database cannot be used to sign in.
    return hashlib.sha256(token.encode()).hexdigest()


def now_ms():
    return int(time.time() * 1000)


def public_user(user):
    return {"name": user["name"], "role": user["role"]}


def current_user(request: Request):
    """The signed-in user, from the server's own records. Nothing the browser says about itself is trusted."""
    token = request.cookies.get(COOKIE)
    if not token:
        return None
    return request.app.state.db.execute(
        """SELECT users.id, users.name, users.role FROM sessions JOIN users ON users.id = sessions.user_id
           WHERE token_hash = ? AND expires_at > ?""",
        (hash_token(token), now_ms()),
    ).fetchone()


def end_session(request):
    if token := request.cookies.get(COOKIE):
        request.app.state.db.execute("DELETE FROM sessions WHERE token_hash = ?", (hash_token(token),))


def cookie_options(request):
    return {"path": "/", "httponly": True, "samesite": "strict", "secure": request.app.state.secure_cookies}


def sign_in_limit(request: Request):
    if not request.app.state.limiter.allow(f"sign-in:{request.client.host}", 10):
        raise HTTPException(429)


class Credentials(BaseModel):
    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=200)


@router.get("/api/session")
async def read_session(user=Depends(current_user)):
    return {"user": user and public_user(user)}


@router.post("/api/session", dependencies=[Depends(sign_in_limit)])
async def sign_in(credentials: Credentials, request: Request):
    db = request.app.state.db
    user = db.execute("SELECT * FROM users WHERE username = ?", (credentials.username,)).fetchone()
    matches = password_matches(credentials.password, user["password_hash"] if user else UNKNOWN_USER_HASH)
    if not user or not matches:
        return JSONResponse({"error": "The username or password is not right."}, status_code=401)

    end_session(request)
    db.execute("DELETE FROM sessions WHERE expires_at <= ?", (now_ms(),))
    token = secrets.token_urlsafe(32)
    db.execute("INSERT INTO sessions VALUES (?, ?, ?)", (hash_token(token), user["id"], now_ms() + LIFETIME_SECONDS * 1000))
    response = JSONResponse({"user": public_user(user)})
    response.set_cookie(COOKIE, token, max_age=LIFETIME_SECONDS, **cookie_options(request))
    return response


@router.delete("/api/session", status_code=204)
async def sign_out(request: Request):
    end_session(request)
    response = Response(status_code=204)
    response.delete_cookie(COOKIE, **cookie_options(request))
    return response
