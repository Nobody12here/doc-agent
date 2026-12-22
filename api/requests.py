"""Demo records and the requests citizens make about them.

The assistant may only prepare a draft for the signed-in citizen. Submitting is a separate API call the
citizen makes from the page; approving and rejecting belong to the officer. Every change of status goes
through `move`, which checks it is allowed and writes it to the timeline.
"""

import json
import time

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, field_validator

from .sessions import current_user

router = APIRouter()

SCHEMA = """
  CREATE TABLE IF NOT EXISTS records (
    id TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL UNIQUE REFERENCES users (id) ON DELETE CASCADE,
    full_name TEXT NOT NULL,
    address TEXT NOT NULL
  ) STRICT;
  CREATE TABLE IF NOT EXISTS requests (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    kind TEXT NOT NULL CHECK (kind IN ('correction', 'complaint')),
    status TEXT NOT NULL CHECK (status IN ('draft', 'pending', 'approved', 'rejected', 'withdrawn')),
    details TEXT NOT NULL,
    created_at INTEGER NOT NULL
  ) STRICT;
  CREATE TABLE IF NOT EXISTS request_events (
    request_id INTEGER NOT NULL REFERENCES requests (id) ON DELETE CASCADE,
    status TEXT NOT NULL,
    actor TEXT NOT NULL,
    note TEXT NOT NULL,
    created_at INTEGER NOT NULL
  ) STRICT;
  -- Who did what to a request: submitted, withdrew, approved, rejected.
  CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    action TEXT NOT NULL,
    target TEXT NOT NULL,
    detail TEXT NOT NULL,
    created_at INTEGER NOT NULL
  ) STRICT;
"""

# Obviously made up. The first name has a typo on purpose, so there is something to correct.
DEMO_RECORDS = {
    "citizen": ("DEMO-REC-0001", "Demo Citzen", "House 12, Street 4, Sector X-0, Demo Town"),
    "citizen2": ("DEMO-REC-0002", "Sample Citizen", "Flat 3, Block Z, Sample Colony, Demo Town"),
}

FIELDS = {"full_name": "Full name", "address": "Address"}
# Column names come only from this fixed map, never from input.
FIELDS_SQL = {"full_name": "full_name", "address": "address"}
CATEGORIES = {"water_supply": "Water supply", "street_light": "Street light", "sanitation": "Rubbish and sanitation", "other": "Other"}
# Who may move a request from one status to another. Officers act in phase 5.
MOVES = {
    ("draft", "pending"): "citizen",
    ("draft", "withdrawn"): "citizen",
    ("pending", "approved"): "officer",
    ("pending", "rejected"): "officer",
}
STATUS_WORDS = {
    "draft": "Draft, not sent",
    "pending": "Awaiting officer approval",
    "approved": "Approved",
    "rejected": "Rejected",
    "withdrawn": "Withdrawn",
}


def now_ms():
    return int(time.time() * 1000)


def reference(request_id):
    return f"SA-DEMO-{request_id:06d}"


def request_id_from(text):
    """`SA-DEMO-000101` -> 101. Anything else -> None."""
    prefix = "SA-DEMO-"
    text = text.strip().upper()
    digits = text[len(prefix):]
    return int(digits) if text.startswith(prefix) and len(digits) == 6 and digits.isdigit() else None


def add_demo_records(db):
    for username, (record_id, full_name, address) in DEMO_RECORDS.items():
        db.execute(
            "INSERT INTO records SELECT ?, id, ?, ? FROM users WHERE username = ? ON CONFLICT DO NOTHING",
            (record_id, full_name, address, username),
        )


class Correction(BaseModel):
    field: str = Field(pattern=r"^(full_name|address)$")
    new_value: str = Field(min_length=2, max_length=120)

    @field_validator("new_value")
    @classmethod
    def one_line(cls, value):
        value = " ".join(value.split())
        if not any(character.isalpha() for character in value):
            raise ValueError("needs letters")
        return value


class Complaint(BaseModel):
    category: str = Field(pattern=r"^(water_supply|street_light|sanitation|other)$")
    location: str = Field(min_length=3, max_length=120)
    description: str = Field(min_length=10, max_length=500)


def draft_correction(db, user_id, correction):
    """Returns (request, None) or (None, reason). The record itself is never changed here."""
    record = db.execute("SELECT * FROM records WHERE user_id = ?", (user_id,)).fetchone()
    if not record:
        return None, "This account has no demo record to correct."
    before = record[correction.field]
    if before.casefold() == correction.new_value.casefold():
        return None, "The new value is the same as the one on the record."
    details = {"record_id": record["id"], "field": correction.field, "before": before, "after": correction.new_value}
    return create(db, user_id, "correction", details), None


def draft_complaint(db, user_id, complaint):
    return create(db, user_id, "complaint", complaint.model_dump()), None


def create(db, user_id, kind, details):
    cursor = db.execute(
        "INSERT INTO requests (user_id, kind, status, details, created_at) VALUES (?, ?, 'draft', ?, ?)",
        (user_id, kind, json.dumps(details, ensure_ascii=False), now_ms()),
    )
    log(db, cursor.lastrowid, "draft", "assistant", "Draft prepared by the assistant. Nothing is sent until you submit it.")
    return load(db, cursor.lastrowid)


def log(db, request_id, status, actor, note):
    db.execute("INSERT INTO request_events VALUES (?, ?, ?, ?, ?)", (request_id, status, actor, note, now_ms()))


def move(db, request_id, to, actor, note, by=None):
    """The only way a status changes. Returns False if this move is not allowed from the current status.

    `by`: the signed-in user who made the move, written to the audit log.
    """
    row = db.execute("SELECT status FROM requests WHERE id = ?", (request_id,)).fetchone()
    if not row or MOVES.get((row["status"], to)) != actor:
        return False
    # The WHERE on status means two clicks at once cannot both succeed.
    changed = db.execute("UPDATE requests SET status = ? WHERE id = ? AND status = ?", (to, request_id, row["status"])).rowcount
    if changed:
        log(db, request_id, to, actor, note)
        if by is not None:
            db.execute("INSERT INTO audit_log (user_id, action, target, detail, created_at) VALUES (?, ?, ?, ?, ?)",
                       (by, ACTIONS[to], reference(request_id), note, now_ms()))
    return bool(changed)


ACTIONS = {"pending": "Submitted", "withdrawn": "Withdrew draft", "approved": "Approved", "rejected": "Rejected"}


def approve(db, request_id, officer_id):
    """Approves and, for a correction, changes the record, both or neither. Returns None or the reason it could not."""
    from .database import transaction  # Here, because database imports this module.

    with transaction(db):
        row = db.execute("SELECT kind, status, details FROM requests WHERE id = ?", (request_id,)).fetchone()
        if not row or row["status"] != "pending":
            return "This request is not waiting for a decision."
        details = json.loads(row["details"])
        note = "Accepted by an officer. It has been passed to the team that deals with it."
        if row["kind"] == "correction":
            field = details["field"]  # Checked against FIELDS when the draft was made; never from this request.
            current = db.execute(f"SELECT {FIELDS_SQL[field]} FROM records WHERE id = ?", (details["record_id"],)).fetchone()[0]
            if current != details["before"]:
                return "The record has changed since this request was made. Reject it and ask for a new request."
            db.execute(f"UPDATE records SET {FIELDS_SQL[field]} = ? WHERE id = ?", (details["after"], details["record_id"]))
            note = f"Approved by an officer. Your record now shows the new {FIELDS[field].lower()}."
        if not move(db, request_id, "approved", "officer", note, by=officer_id):
            return "This request is not waiting for a decision."
    return None


def reject(db, request_id, officer_id, reason):
    note = f"Rejected by an officer. Your record was not changed. Reason: {reason}"
    return None if move(db, request_id, "rejected", "officer", note, by=officer_id) else "This request is not waiting for a decision."


def load(db, request_id, user_id=None):
    """A request with its timeline, or None. With `user_id`, only that citizen's own."""
    row = db.execute("SELECT * FROM requests WHERE id = ?", (request_id,)).fetchone()
    if not row or (user_id is not None and row["user_id"] != user_id):
        return None
    details = json.loads(row["details"])
    events = db.execute(
        "SELECT status, actor, note, created_at FROM request_events WHERE request_id = ? ORDER BY rowid", (request_id,)
    )
    summary = {
        "reference": reference(row["id"]),
        "kind": row["kind"],
        "status": row["status"],
        "status_words": STATUS_WORDS[row["status"]],
        "created_at": row["created_at"],
        "timeline": [dict(event) for event in events],
    }
    if row["kind"] == "correction":
        summary |= {"title": f"Correct {FIELDS[details['field']].lower()}", "field": FIELDS[details["field"]],
                    "record_id": details["record_id"], "from": details["before"], "to": details["after"]}
    else:
        summary |= {"title": f"Complaint: {CATEGORIES[details['category']]}", "category": CATEGORIES[details["category"]],
                    "location": details["location"], "description": details["description"]}
    return summary


def list_for(db, user_id, limit=20):
    rows = db.execute("SELECT id FROM requests WHERE user_id = ? AND status != 'withdrawn' ORDER BY id DESC LIMIT ?", (user_id, limit))
    return [load(db, row["id"]) for row in rows]


def citizen(user=Depends(current_user)):
    if not user:
        raise HTTPException(401)
    if user["role"] != "citizen":
        raise HTTPException(403)
    return user


def own(request, reference_text, user):
    request_id = request_id_from(reference_text)
    found = request_id and load(request.app.state.db, request_id, user["id"])
    # Someone else's request gets the same answer as one that does not exist.
    if not found:
        raise HTTPException(404)
    return request_id, found


@router.get("/api/requests")
async def my_requests(request: Request, user=Depends(citizen)):
    db = request.app.state.db
    record = db.execute("SELECT id, full_name, address FROM records WHERE user_id = ?", (user["id"],)).fetchone()
    return {"record": record and dict(record), "requests": list_for(db, user["id"])}


@router.get("/api/requests/{reference_text}")
async def read_request(reference_text: str, request: Request, user=Depends(citizen)):
    return {"request": own(request, reference_text, user)[1]}


@router.post("/api/requests/{reference_text}/submit")
async def submit(reference_text: str, request: Request, user=Depends(citizen)):
    request_id, _ = own(request, reference_text, user)
    db = request.app.state.db
    if not move(db, request_id, "pending", "citizen", "Submitted by you. An officer will check it before anything changes.", by=user["id"]):
        raise HTTPException(409)
    return {"request": load(db, request_id)}


@router.post("/api/requests/{reference_text}/withdraw")
async def withdraw(reference_text: str, request: Request, user=Depends(citizen)):
    request_id, _ = own(request, reference_text, user)
    db = request.app.state.db
    if not move(db, request_id, "withdrawn", "citizen", "Draft discarded by you.", by=user["id"]):
        raise HTTPException(409)
    return {"request": load(db, request_id)}
