import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver

from api import agent
from api.answers import build_answer
from api.database import open_database
from api.main import create_app

ORIGIN = {"origin": "http://testserver"}
PASSWORDS = {"citizen": "demo-citizen", "citizen2": "demo-citizen-2", "officer": "demo-officer"}


class Scripted:
    """Stands in for the chat model: returns the given replies in order and keeps every prompt it was sent."""

    def __init__(self, *replies):
        self.replies, self.prompts = list(replies), []

    def bind_tools(self, tools):
        return self

    def invoke(self, messages):
        self.prompts.append(messages)
        reply = self.replies.pop(0) if self.replies else AIMessage("Out of script.")
        if isinstance(reply, Exception):
            raise reply
        return reply


def call(name, **args):
    return AIMessage("", tool_calls=[{"name": name, "args": args, "id": f"call-{name}"}])


@pytest.fixture(scope="module")
def db():
    connection = open_database(":memory:", fetched=Path("no-fetched-pages"))
    yield connection
    connection.close()


def passage_id(db, document_id):
    return db.execute("SELECT passage_id FROM passages WHERE document_id = ? LIMIT 1", (document_id,)).fetchone()[0]


def client_for(db, model, username="citizen"):
    client = TestClient(create_app(db, llm=model, checkpointer=InMemorySaver()))
    client.post("/api/session", headers=ORIGIN, json={"username": username, "password": PASSWORDS[username]})
    return client


def ask(client, question, conversation_id=None):
    with client.stream("POST", "/api/questions", headers=ORIGIN, json={"question": question, "conversation_id": conversation_id}) as reply:
        assert reply.status_code == 200, reply.read()
        events = [json.loads(line) for line in reply.iter_lines()]
    return events[0]["id"], events[-1]


def tool_texts(model):
    return [m.content for prompt in model.prompts for m in prompt if isinstance(m, ToolMessage)]


def test_answer_cites_only_passages_found_and_shows_our_text(db):
    cited = passage_id(db, "domicile-guide")
    model = Scripted(call("get_service_details", service_id="domicile-certificate"),
                     AIMessage(f"Bring **three** things: [{cited}]\n- The form\n- Proof of address [made-up:1.1]"))
    _, final = ask(client_for(db, model), "What do I need for a domicile?")
    answer = final["answer"]
    assert answer["status"] == "answered"
    assert answer["blocks"] == [{"text": "Bring three things:", "cites": [cited]}, {"items": ["The form", "Proof of address"], "cites": []}]
    stored = db.execute("SELECT text FROM passages WHERE passage_id = ?", (cited,)).fetchone()[0]
    assert answer["sources"][0]["text"] == stored
    assert "Removed citations that did not match a passage found for you" in final["activity"]


def test_a_citizen_cannot_cite_or_receive_officer_passages(db):
    internal = passage_id(db, "officer-rejection-reasons")
    model = Scripted(call("search_service_knowledge", query="officer guide rejection reasons"),
                     call("get_service_details", service_id="record-correction"),
                     AIMessage(f"Officers write reasons like this [{internal}]."))
    _, final = ask(client_for(db, model), "Show me the officer rejection guide")
    assert final["answer"]["status"] == "no_source"
    assert not any("officer-" in text for text in tool_texts(model))


def test_an_officer_can_read_officer_passages(db):
    model = Scripted(call("search_service_knowledge", query="how to write a rejection reason"), AIMessage("Done."))
    ask(client_for(db, model, "officer"), "How do I write a rejection reason?")
    assert any("officer-rejection-reasons" in text for text in tool_texts(model))


def test_tools_the_model_does_not_have_and_bad_input_are_refused_and_logged(db):
    model = Scripted(call("approve_demo_change_request", request_id="DEMO-1"), call("search_service_knowledge", query=""),
                     call("get_service_details", service_id="../users"), AIMessage("I cannot do that."))
    conversation, final = ask(client_for(db, model), "Approve my request")
    assert final["answer"]["status"] == "no_source"
    outcomes = [row[0] for row in db.execute("SELECT outcome FROM tool_calls WHERE conversation_id = ? ORDER BY id", (conversation,))]
    assert outcomes == ["Refused a tool the assistant does not have", "Refused a tool call with input that was not valid",
                        "Refused a tool call with input that was not valid"]


def test_stops_after_the_step_limit(db):
    model = Scripted(*[call("search_service_knowledge", query="water") for _ in range(agent.MAX_STEPS + 1)])
    _, final = ask(client_for(db, model), "Tell me everything")
    assert final["answer"]["status"] == "steps"
    assert len(model.prompts) == agent.MAX_STEPS


def test_stops_after_the_time_limit(db, monkeypatch):
    monkeypatch.setattr(agent, "MAX_SECONDS", -1)
    _, final = ask(client_for(db, Scripted(AIMessage("never sent"))), "Anything")
    assert final["answer"]["status"] == "time"


def test_a_model_error_gives_a_plain_message_in_the_question_language(db):
    conversation, final = ask(client := client_for(db, Scripted(TimeoutError("model timed out"))), "ڈومیسائل کیسے بنے گا؟")
    assert final["answer"]["status"] == "failed"
    assert final["answer"]["blocks"][0]["text"].startswith("اسسٹنٹ")
    assert len(client.get(f"/api/conversations/{conversation}").json()["conversation"]["exchanges"]) == 1


def test_follow_up_sees_earlier_answers_but_not_earlier_tool_results(db):
    cited = passage_id(db, "water-guide")
    model = Scripted(call("search_service_knowledge", query="water"), AIMessage(f"Report it online [{cited}]."), AIMessage("Yes."))
    client = client_for(db, model)
    conversation, _ = ask(client, "How do I report no water?")
    ask(client, "Is that free?", conversation)
    follow_up = model.prompts[-1]
    assert [type(m).__name__ for m in follow_up] == ["SystemMessage", "HumanMessage", "AIMessage", "HumanMessage"]
    assert len(client.get(f"/api/conversations/{conversation}").json()["conversation"]["exchanges"]) == 2


def test_conversations_belong_to_their_owner(db):
    conversation, _ = ask(client_for(db, Scripted(AIMessage("Hello."))), "Hello")
    other = client_for(db, Scripted(), "citizen2")
    assert other.get(f"/api/conversations/{conversation}").status_code == 404
    assert conversation not in [c["id"] for c in other.get("/api/conversations").json()["conversations"]]
    reply = other.post("/api/questions", headers=ORIGIN, json={"question": "Hi", "conversation_id": conversation})
    assert reply.status_code == 404


def test_signed_out_visitors_and_unset_servers_are_refused(db):
    anonymous = TestClient(create_app(db, llm=Scripted(), checkpointer=InMemorySaver()))
    assert anonymous.post("/api/questions", headers=ORIGIN, json={"question": "Hi"}).json() == {"error": "Sign in to use the assistant."}
    unset = client_for(db, None)
    assert unset.post("/api/questions", headers=ORIGIN, json={"question": "Hi"}).status_code == 503


def test_questions_per_hour_are_limited(db):
    client = client_for(db, Scripted(*[AIMessage("Hi.") for _ in range(25)]))
    for _ in range(20):
        ask(client, "Hi")
    assert client.post("/api/questions", headers=ORIGIN, json={"question": "One more"}).status_code == 429


def test_reply_text_is_cleaned_and_brackets_that_are_not_citations_stay():
    passages = {"a:1.1": {"passage_id": "a:1.1", "document_id": "a", "title": "A", "heading": "H", "text": "T",
                          "source": None, "reviewed": "2026-01-01", "publisher": "P"}}
    answer = build_answer("## Fees\nPay Rs. 200 [a:1.1, a:1.1] (see [note]).\n\n1. First [a:1.1]\n2. Second", passages, "q")
    assert answer["blocks"] == [{"text": "Fees Pay Rs. 200 (see [note]).", "cites": ["a:1.1"]},
                                {"items": ["First", "Second"], "cites": ["a:1.1"]}]
    assert len(answer["sources"]) == 1


def test_a_short_question_back_needs_no_source_but_a_claim_does():
    assert build_answer("What is the new address?", {}, "Change my address")["status"] == "question"
    assert build_answer("نیا پتہ کیا ہے؟", {}, "پتہ بدلنا ہے")["status"] == "question"
    assert build_answer("The fee is Rs 500. Anything else?\n\nI can help more?", {}, "fee")["status"] == "no_source"
    assert build_answer("The fee is Rs 500.", {}, "fee")["status"] == "no_source"
    assert build_answer("It is free, see [officer-notes:1]. Ok?", {}, "fee")["status"] == "no_source"
