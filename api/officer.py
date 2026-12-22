"""The officer's queue, decisions and audit log. Officers only, checked on every route."""

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from . import requests
from .sessions import current_user

router = APIRouter(prefix="/api/officer")
VIEWS = {"pending": ("pending",), "decided": ("approved", "rejected"), "all": ("pending", "approved", "rejected")}


def officer(user=Depends(current_user)):
    if not user:
        raise HTTPException(401)
    if user["role"] != "officer":
        raise HTTPException(403)
    return user


def with_citizen(db, request_id):
    """A submitted request with the citizen's name and the record as it is now. Drafts stay private to the citizen."""
    found = requests.load(db, request_id)
    if not found or found["status"] in ("draft", "withdrawn"):
        return None
    citizen = db.execute("SELECT name FROM users JOIN requests ON requests.user_id = users.id WHERE requests.id = ?", (request_id,))
    found["citizen"] = citizen.fetchone()[0]
    if found["kind"] == "correction":
        column = {"Full name": "full_name", "Address": "address"}[found["field"]]
        now = db.execute(f"SELECT {column} FROM records WHERE id = ?", (found["record_id"],)).fetchone()[0]
        found["record_now"] = now
        found["record_changed"] = found["status"] == "pending" and now != found["from"]
    return found


def find(request, reference_text):
    number = requests.request_id_from(reference_text)
    found = number and with_citizen(request.app.state.db, number)
    if not found:
        raise HTTPException(404)
    return number, found


@router.get("/requests")
async def queue(request: Request, view: str = Query("pending", pattern=r"^(pending|decided|all)$"),
                kind: str | None = Query(None, pattern=r"^(correction|complaint)$"), user=Depends(officer)):
    db = request.app.state.db
    statuses = VIEWS[view]
    rows = db.execute(
        f"""SELECT requests.id FROM requests WHERE status IN ({",".join("?" * len(statuses))})
            AND (? IS NULL OR kind = ?) ORDER BY status = 'pending' DESC, id DESC LIMIT 100""",
        (*statuses, kind, kind),
    )
    waiting = db.execute("SELECT count(*) FROM requests WHERE status = 'pending'").fetchone()[0]
    return {"requests": [with_citizen(db, row["id"]) for row in rows], "waiting": waiting}


@router.get("/requests/{reference_text}")
async def read(reference_text: str, request: Request, user=Depends(officer)):
    return {"request": find(request, reference_text)[1]}


class Rejection(BaseModel):
    reason: str = Field(min_length=10, max_length=500)


def decided(request, number, problem):
    if problem:
        return JSONResponse({"error": problem}, status_code=409)
    return {"request": with_citizen(request.app.state.db, number)}


@router.post("/requests/{reference_text}/approve")
async def approve(reference_text: str, request: Request, user=Depends(officer)):
    number, _ = find(request, reference_text)
    return decided(request, number, requests.approve(request.app.state.db, number, user["id"]))


@router.post("/requests/{reference_text}/reject")
async def reject(reference_text: str, body: Rejection, request: Request, user=Depends(officer)):
    number, _ = find(request, reference_text)
    reason = " ".join(body.reason.split())
    return decided(request, number, requests.reject(request.app.state.db, number, user["id"], reason))


@router.get("/audit")
async def audit(request: Request, user=Depends(officer)):
    """Decisions and assistant tool calls together, newest first: who did what, and when."""
    rows = request.app.state.db.execute(
        """SELECT * FROM (
             SELECT audit_log.created_at, users.name AS who, users.role, audit_log.action, audit_log.target, audit_log.detail
             FROM audit_log JOIN users ON users.id = audit_log.user_id
             UNION ALL
             SELECT tool_calls.created_at, users.name, users.role, 'Assistant tool: ' || tool, 'Conversation', outcome
             FROM tool_calls JOIN users ON users.id = tool_calls.user_id
           ) ORDER BY created_at DESC LIMIT 200"""
    )
    return {"entries": [dict(row) for row in rows]}
