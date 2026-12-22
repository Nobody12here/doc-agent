from pathlib import Path

import pytest
from langchain_core.messages import AIMessage

from api import requests
from api.database import open_database
from tests.test_assistant import ORIGIN, Scripted, ask, call, client_for


@pytest.fixture
def db():
    connection = open_database(":memory:", fetched=Path("no-fetched-pages"))
    yield connection
    connection.close()


def record(db, username="citizen"):
    return dict(db.execute(
        "SELECT full_name, address FROM records JOIN users ON users.id = records.user_id WHERE username = ?", (username,)
    ).fetchone())


def draft_name(db, username="citizen", new_value="Demo Citizen"):
    model = Scripted(call("draft_record_correction", field="full_name", new_value=new_value), AIMessage("Check the draft, then press Submit."))
    client = client_for(db, model, username)
    conversation, final = ask(client, f"My name should be {new_value}")
    return client, conversation, final


def test_the_assistant_drafts_but_changes_nothing(db):
    before = record(db)
    _, _, final = draft_name(db)
    card = final["answer"]["request"]
    assert final["answer"]["status"] == "answered"
    assert {k: card[k] for k in ("reference", "status", "from", "to")} == {
        "reference": "SA-DEMO-000001", "status": "draft", "from": "Demo Citzen", "to": "Demo Citizen"}
    assert any(step.startswith("Prepared draft SA-DEMO-000001") for step in final["activity"])
    assert record(db) == before


def test_the_citizen_submits_and_the_record_still_waits_for_an_officer(db):
    client, _, _ = draft_name(db)
    reply = client.post("/api/requests/SA-DEMO-000001/submit", headers=ORIGIN)
    assert reply.json()["request"]["status"] == "pending"
    assert [e["status"] for e in reply.json()["request"]["timeline"]] == ["draft", "pending"]
    assert record(db)["full_name"] == "Demo Citzen"
    assert client.post("/api/requests/SA-DEMO-000001/submit", headers=ORIGIN).status_code == 409
    assert client.post("/api/requests/SA-DEMO-000001/withdraw", headers=ORIGIN).status_code == 409
    assert client.post("/api/requests/SA-DEMO-000001/submit").status_code == 403  # No origin: another website.


def test_a_saved_conversation_shows_the_current_status(db):
    client, conversation, _ = draft_name(db)
    client.post("/api/requests/SA-DEMO-000001/submit", headers=ORIGIN)
    exchange = client.get(f"/api/conversations/{conversation}").json()["conversation"]["exchanges"][0]
    assert exchange["answer"]["request"]["status"] == "pending"


def test_requests_belong_to_their_citizen(db):
    draft_name(db)
    other = client_for(db, Scripted(call("get_my_requests", reference="SA-DEMO-000001"), AIMessage("Not found.")), "citizen2")
    for reply in (other.get("/api/requests/SA-DEMO-000001"), other.post("/api/requests/SA-DEMO-000001/submit", headers=ORIGIN)):
        assert reply.status_code == 404
    assert other.get("/api/requests").json()["requests"] == []
    _, final = ask(other, "What is the status of SA-DEMO-000001?")
    assert "request" not in final["answer"]
    assert "Looked up a reference that is not one of your requests" in final["activity"]
    officer = client_for(db, Scripted(), "officer")
    assert officer.get("/api/requests").status_code == 403


def test_officers_cannot_have_the_assistant_draft(db):
    model = Scripted(call("draft_record_correction", field="address", new_value="House 9, Demo Town"), AIMessage("Done."))
    _, final = ask(client_for(db, model, "officer"), "Change my address")
    assert "Refused a tool the assistant does not have" in final["activity"]
    assert db.execute("SELECT count(*) FROM requests").fetchone()[0] == 0


@pytest.mark.parametrize(("args", "step"), [
    ({"field": "full_name", "new_value": "demo citzen"}, "Did not prepare a draft: The new value is the same as the one on the record."),
    ({"field": "role", "new_value": "officer"}, "Refused a tool call with input that was not valid"),
    ({"field": "address", "new_value": "12345"}, "Refused a tool call with input that was not valid"),
    ({"field": "address", "new_value": "x" * 121}, "Refused a tool call with input that was not valid"),
])
def test_drafts_are_checked_by_the_server(db, args, step):
    _, final = ask(client_for(db, Scripted(call("draft_record_correction", **args), AIMessage("Sorry."))), "Fix my record")
    assert step in final["activity"]
    assert db.execute("SELECT count(*) FROM requests").fetchone()[0] == 0


def test_a_complaint_draft(db):
    model = Scripted(call("draft_complaint", category="street_light", location="Street 4, Demo Town",
                          description="The light has been off for a week."), AIMessage("Here is your draft."))
    _, final = ask(client_for(db, model), "The street light is broken")
    assert {k: final["answer"]["request"][k] for k in ("title", "status", "location")} == {
        "title": "Complaint: Street light", "status": "draft", "location": "Street 4, Demo Town"}


def test_status_lookup_answers_without_a_document_source(db):
    draft_name(db)
    model = Scripted(call("get_my_requests"), AIMessage("You have one draft, SA-DEMO-000001."))
    _, final = ask(client_for(db, model), "What is the status of my requests?")
    assert final["answer"]["status"] == "answered"
    assert final["answer"]["request"]["reference"] == "SA-DEMO-000001"


def test_only_the_allowed_moves_happen(db):
    citizen_id = db.execute("SELECT id FROM users WHERE username = 'citizen'").fetchone()[0]
    made, _ = requests.draft_complaint(db, citizen_id, requests.Complaint(category="other", location="Demo Town", description="Ten letters at least."))
    number = requests.request_id_from(made["reference"])
    assert not requests.move(db, number, "approved", "officer", "Too early")
    assert not requests.move(db, number, "pending", "officer", "Not the citizen")
    assert requests.move(db, number, "pending", "citizen", "Sent")
    assert not requests.move(db, number, "approved", "citizen", "Citizens do not approve")
    assert not requests.move(db, number, "approved", "assistant", "Nor does the assistant")
    assert requests.move(db, number, "approved", "officer", "Checked")
    assert requests.load(db, number)["status"] == "approved"


@pytest.mark.parametrize(("text", "number"), [("SA-DEMO-000001", 1), ("sa-demo-000042", 42), ("SA-DEMO-1", None),
                                              ("SA-DEMO-00000x", None), ("1 OR 1=1", None), ("", None)])
def test_references_are_read_strictly(text, number):
    assert requests.request_id_from(text) == number
