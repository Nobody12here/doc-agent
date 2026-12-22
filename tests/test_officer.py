from pathlib import Path

import pytest

from api import requests
from api.database import open_database
from tests.test_assistant import ORIGIN, Scripted, client_for


@pytest.fixture
def db():
    connection = open_database(":memory:", fetched=Path("no-fetched-pages"))
    yield connection
    connection.close()


def user_id(db, username):
    return db.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()[0]


def submitted_name_fix(db, username="citizen", new_value="Demo Citizen"):
    made, _ = requests.draft_correction(db, user_id(db, username), requests.Correction(field="full_name", new_value=new_value))
    assert requests.move(db, requests.request_id_from(made["reference"]), "pending", "citizen", "Sent")
    return made["reference"]


def full_name(db, username="citizen"):
    return db.execute("SELECT full_name FROM records JOIN users ON users.id = records.user_id WHERE username = ?",
                      (username,)).fetchone()[0]


@pytest.fixture
def officer(db):
    return client_for(db, Scripted(), "officer")


def test_the_queue_shows_submitted_requests_but_not_drafts(db, officer):
    reference = submitted_name_fix(db)
    requests.draft_complaint(db, user_id(db, "citizen2"),
                             requests.Complaint(category="other", location="Demo Town", description="Still a draft here."))
    body = officer.get("/api/officer/requests").json()
    assert body["waiting"] == 1
    assert [(r["reference"], r["citizen"], r["record_now"]) for r in body["requests"]] == [(reference, "Demo Citizen", "Demo Citzen")]
    assert officer.get("/api/officer/requests/SA-DEMO-000002").status_code == 404


def test_approving_changes_the_record_once_and_is_audited(db, officer):
    reference = submitted_name_fix(db)
    reply = officer.post(f"/api/officer/requests/{reference}/approve", headers=ORIGIN)
    assert reply.json()["request"]["status"] == "approved"
    assert full_name(db) == "Demo Citizen"
    assert officer.post(f"/api/officer/requests/{reference}/approve", headers=ORIGIN).status_code == 409
    assert officer.post(f"/api/officer/requests/{reference}/reject", headers=ORIGIN, json={"reason": "Changed my mind now"}).status_code == 409
    actions = [(e["who"], e["action"], e["target"]) for e in officer.get("/api/officer/audit").json()["entries"]]
    assert ("Demo Officer", "Approved", reference) in actions


def test_rejecting_needs_a_reason_and_leaves_the_record(db, officer):
    reference = submitted_name_fix(db)
    assert officer.post(f"/api/officer/requests/{reference}/reject", headers=ORIGIN, json={"reason": "  no  "}).status_code == 400
    reply = officer.post(f"/api/officer/requests/{reference}/reject", headers=ORIGIN, json={"reason": "The spelling   matches the documents."})
    assert reply.json()["request"]["status"] == "rejected"
    assert reply.json()["request"]["timeline"][-1]["note"].endswith("Reason: The spelling matches the documents.")
    assert full_name(db) == "Demo Citzen"


def test_a_stale_correction_cannot_be_approved(db, officer):
    first, second = submitted_name_fix(db), submitted_name_fix(db, new_value="Demo Citizenn")
    officer.post(f"/api/officer/requests/{first}/approve", headers=ORIGIN)
    assert officer.get(f"/api/officer/requests/{second}").json()["request"]["record_changed"]
    reply = officer.post(f"/api/officer/requests/{second}/approve", headers=ORIGIN)
    assert reply.status_code == 409 and "changed since" in reply.json()["error"]
    assert full_name(db) == "Demo Citizen"
    assert requests.load(db, requests.request_id_from(second))["status"] == "pending"


def test_citizens_cannot_decide(db):
    reference = submitted_name_fix(db)
    citizen = client_for(db, Scripted(), "citizen")
    for reply in (citizen.get("/api/officer/requests"), citizen.get("/api/officer/audit"),
                  citizen.post(f"/api/officer/requests/{reference}/approve", headers=ORIGIN)):
        assert reply.status_code == 403
    assert full_name(db) == "Demo Citzen"


def test_decisions_need_the_same_origin(db, officer):
    reference = submitted_name_fix(db)
    assert officer.post(f"/api/officer/requests/{reference}/approve").status_code == 403
    assert full_name(db) == "Demo Citzen"


def test_the_audit_log_includes_assistant_tool_calls(db, officer):
    db.execute("INSERT INTO tool_calls (conversation_id, user_id, tool, input, outcome, created_at) "
               "SELECT 'c1', id, 'search_service_knowledge', '{}', 'ok', 1 FROM users WHERE username = 'citizen'")
    entries = officer.get("/api/officer/audit").json()["entries"]
    assert {"who": "Demo Citizen", "action": "Assistant tool: search_service_knowledge"}.items() <= entries[-1].items()
