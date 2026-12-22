import json
import logging
import secrets
import time

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from . import requests
from .agent import cost, final_reply, start_state
from .answers import build_answer, notice
from .sessions import current_user

router = APIRouter()
log = logging.getLogger("sahulat")
QUESTIONS_PER_HOUR = 20


def signed_in(user=Depends(current_user)):
    if not user:
        raise HTTPException(401)
    return user


def own_conversation(db, conversation_id, user):
    return db.execute("SELECT id FROM conversations WHERE id = ? AND user_id = ?", (conversation_id, user["id"])).fetchone()


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    conversation_id: str | None = Field(default=None, max_length=40, pattern=r"^[\w-]+$")


def line(event):
    return json.dumps(event, ensure_ascii=False) + "\n"


def answer_stream(app, user, conversation_id, question):
    """Runs the graph, sending each step as it happens, then the checked answer. Every turn is saved."""
    db, graph = app.state.db, app.state.agent()
    config = {"configurable": {"thread_id": conversation_id, "user_id": user["id"], "role": user["role"]}}
    yield line({"type": "conversation", "id": conversation_id})
    activity, state, streamed = [], None, 0
    try:
        for update in graph.stream(start_state(graph, config, question), config, stream_mode="values"):
            state = update
            for step in update["activity"][len(activity):]:
                activity.append(step)
                streamed += 1
                yield line({"type": "activity", "text": step})
        if state["stopped"]:
            answer = notice(state["stopped"], question)
            activity.append(f"Stopped: the {state['stopped']} limit for one question was reached")
        else:
            answer = build_answer(final_reply(state), state["passages"], question, uncited_ok=bool(state["requests"]))
            if shown := [r for r in state["requests"] if r]:
                # The card is read from our records, never from what the model wrote.
                answer["request"] = requests.load(db, requests.request_id_from(shown[-1]), user["id"])
            if answer.pop("refused"):
                activity.append("Removed citations that did not match a passage found for you")
            if answer["status"] == "answered" and answer["sources"]:
                activity.append(f"Checked that all {len(answer['sources'])} sources were found for you in this question")
            elif answer["status"] == "question":
                activity.append("Asked you for a missing detail instead of guessing")
            elif answer["status"] == "answered":
                activity.append("About your own request, so the details come from your records rather than documents")
            else:
                activity.append("No source supported the reply, so a fixed answer was shown instead")
        activity.append(f"Used {state['steps']} model steps, about ${cost(state):.4f} at the paid price")
    except Exception:
        log.exception("Assistant failed")
        answer = notice("failed", question)
        activity.append("Stopped: the model service did not answer")
    for step in activity[streamed:]:
        yield line({"type": "activity", "text": step})
    position = db.execute("SELECT count(*) FROM exchanges WHERE conversation_id = ?", (conversation_id,)).fetchone()[0]
    now = int(time.time() * 1000)
    db.execute(
        "INSERT INTO exchanges VALUES (?, ?, ?, ?, ?, ?)",
        (conversation_id, position, question, json.dumps(answer, ensure_ascii=False), json.dumps(activity, ensure_ascii=False), now),
    )
    db.execute("UPDATE conversations SET updated_at = ? WHERE id = ?", (now, conversation_id))
    yield line({"type": "answer", "answer": answer, "activity": activity})


@router.post("/api/questions")
async def ask(body: Question, request: Request, user=Depends(signed_in)):
    app = request.app
    if not app.state.agent:
        return JSONResponse({"error": "The assistant is not set up on this server."}, status_code=503)
    if not app.state.limiter.allow(f"ask:{user['id']}", QUESTIONS_PER_HOUR, window=3600):
        return JSONResponse({"error": f"You can ask {QUESTIONS_PER_HOUR} questions an hour. Try again later."}, status_code=429)
    conversation_id = body.conversation_id
    if conversation_id and not own_conversation(app.state.db, conversation_id, user):
        raise HTTPException(404)
    if not conversation_id:
        conversation_id = secrets.token_urlsafe(12)
        app.state.db.execute(
            "INSERT INTO conversations VALUES (?, ?, ?, ?)", (conversation_id, user["id"], body.question[:80], int(time.time() * 1000))
        )
    return StreamingResponse(answer_stream(app, user, conversation_id, body.question), media_type="application/x-ndjson")


@router.get("/api/conversations")
async def list_conversations(request: Request, user=Depends(signed_in)):
    rows = request.app.state.db.execute(
        "SELECT id, title, updated_at FROM conversations WHERE user_id = ? ORDER BY updated_at DESC LIMIT 20", (user["id"],)
    )
    return {"conversations": [dict(row) for row in rows]}


@router.get("/api/conversations/{conversation_id}")
async def read_conversation(conversation_id: str, request: Request, user=Depends(signed_in)):
    db = request.app.state.db
    # Someone else's conversation gets the same answer as one that does not exist.
    if not own_conversation(db, conversation_id, user):
        raise HTTPException(404)
    rows = db.execute(
        "SELECT question, answer, activity FROM exchanges WHERE conversation_id = ? ORDER BY position", (conversation_id,)
    )
    exchanges = [{"question": r["question"], "answer": json.loads(r["answer"]), "activity": json.loads(r["activity"])} for r in rows]
    for exchange in exchanges:
        # A saved card would show the status of the day it was drafted; show today's instead.
        if card := exchange["answer"].get("request"):
            exchange["answer"]["request"] = requests.load(db, requests.request_id_from(card["reference"]), user["id"])
    return {"conversation": {"id": conversation_id, "exchanges": exchanges}}

