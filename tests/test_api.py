import json
from pathlib import Path
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient

from api.database import DEMO_ACCOUNTS, open_database
from api.fetch_icta import to_document
from api.main import create_app

ORIGIN = {"origin": "http://testserver"}
ACCOUNT = {a["role"]: a for a in DEMO_ACCOUNTS}


@pytest.fixture(scope="module")
def db():
    # The made-up library, whether or not this machine has fetched the real pages.
    connection = open_database(":memory:", fetched=Path("no-fetched-pages"))
    yield connection
    connection.close()


@pytest.fixture(scope="module")
def client(db):
    with TestClient(create_app(db)) as client:
        yield client


@pytest.fixture
def strict(db):
    """A fresh app, because the sign-in limit counts tries."""
    with TestClient(create_app(db, secure_cookies=True)) as client:
        yield client


def count(db, where):
    return db.execute(f"SELECT count(*) FROM documents WHERE {where}").fetchone()[0]


def use_session(client, session):
    client.cookies.clear()
    if session:
        client.cookies.set("session", session)


def get(client, url, session=None):
    use_session(client, session)
    return client.get(url)


def session_for(client, role):
    client.cookies.clear()
    reply = client.post("/api/session", headers=ORIGIN, json={"username": ACCOUNT[role]["username"], "password": ACCOUNT[role]["password"]})
    return reply.cookies["session"]


def test_library_has_20_to_50_documents_in_both_languages_for_both_audiences(db):
    assert 20 <= count(db, "true") <= 50
    assert count(db, "language = 'ur'") > 0
    assert count(db, "audience = 'internal'") > 0
    assert count(db, "audience = 'internal' AND id NOT LIKE 'officer-%'") == 0
    assert count(db, "audience = 'public' AND id LIKE 'officer-%'") == 0


def test_every_service_has_a_public_guide(client):
    services = get(client, "/api/services").json()["services"]
    assert len(services) == 8
    for item in services:
        service = get(client, f"/api/services/{item['id']}").json()["service"]
        assert service["requirements"] and service["steps"]
        assert get(client, f"/api/documents/{service['guide']['id']}").status_code == 200


@pytest.mark.parametrize("account", DEMO_ACCOUNTS, ids=lambda a: a["username"])
def test_accepts_each_demo_account(client, account):
    client.cookies.clear()
    reply = client.post("/api/session", headers=ORIGIN, json={"username": account["username"], "password": account["password"]})
    user = {"name": account["name"], "role": account["role"]}
    assert reply.json() == {"user": user}
    cookie = reply.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie and "path=/" in cookie and "secure" not in cookie
    assert get(client, "/api/session", reply.cookies["session"]).json() == {"user": user}


def test_same_answer_for_wrong_password_and_unknown_user(strict):
    wrong = strict.post("/api/session", headers=ORIGIN, json={"username": "officer", "password": "nope"})
    unknown = strict.post("/api/session", headers=ORIGIN, json={"username": "nobody", "password": "nope"})
    assert (wrong.status_code, unknown.status_code) == (401, 401)
    assert wrong.content == unknown.content
    assert "set-cookie" not in wrong.headers


def test_refuses_requests_from_another_website_or_with_no_origin(strict):
    body = {"username": "officer", "password": "demo-officer"}
    assert strict.post("/api/session", headers={"origin": "https://evil.example"}, json=body).status_code == 403
    assert strict.post("/api/session", json=body).status_code == 403


def test_ignores_a_role_sent_by_the_browser(strict):
    reply = strict.post("/api/session", headers=ORIGIN, json={"username": "citizen", "password": "demo-citizen", "role": "officer"})
    assert reply.json()["user"]["role"] == "citizen"
    assert "secure" in reply.headers["set-cookie"].lower()


@pytest.mark.parametrize("body", [{"username": "officer"}, {"username": 5, "password": "x"}, {"username": "x" * 51, "password": "x"}])
def test_refuses_malformed_input_without_showing_internals(strict, body):
    reply = strict.post("/api/session", headers=ORIGIN, json=body)
    assert reply.status_code == 400
    assert reply.json() == {"error": "This request could not be read. Check what you entered."}


def test_refuses_an_oversized_body(strict):
    reply = strict.post("/api/session", headers=ORIGIN, json={"username": "x", "password": "y" * 40_000})
    assert reply.status_code == 413


def test_stops_repeated_tries(strict):
    replies = [strict.post("/api/session", headers=ORIGIN, json={"username": "officer", "password": "nope"}) for _ in range(11)]
    assert replies[-1].status_code == 429


def test_session_ends_on_the_server_at_sign_out(client):
    session = session_for(client, "citizen")
    use_session(client, session)
    assert client.delete("/api/session", headers=ORIGIN).status_code == 204
    assert get(client, "/api/session", session).json() == {"user": None}


def test_session_expires_and_token_is_not_stored(client, db):
    session = session_for(client, "officer")
    assert db.execute("SELECT count(*) FROM sessions WHERE token_hash = ?", (session,)).fetchone()[0] == 0
    db.execute("UPDATE sessions SET expires_at = 1")
    assert get(client, "/api/session", session).json() == {"user": None}


def test_internal_documents_are_for_officers_only(client, db):
    citizen, officer = session_for(client, "citizen"), session_for(client, "officer")
    internal = [row[0] for row in db.execute("SELECT id FROM documents WHERE audience = 'internal'")]
    for doc_id in internal:
        for session in (None, "made-up", citizen):
            assert get(client, f"/api/documents/{doc_id}", session).status_code == 404
        assert get(client, f"/api/documents/{doc_id}", officer).json()["document"]["audience"] == "internal"
    assert get(client, "/api/documents/not-real", citizen).content == get(client, f"/api/documents/{internal[0]}", citizen).content


def test_internal_documents_left_off_service_page_unless_officer(client):
    citizen, officer = session_for(client, "citizen"), session_for(client, "officer")

    def audiences(session=None):
        return [d["audience"] for d in get(client, "/api/services/record-correction", session).json()["service"]["documents"]]

    assert "internal" not in audiences()
    assert "internal" not in audiences(citizen)
    assert "internal" in audiences(officer)


def test_id_is_text_not_sql(client):
    assert get(client, f"/api/documents/{quote(chr(39).join(['x', ' OR audience=', 'internal', '']))}").status_code == 404


def test_unknown_address_and_no_store(client):
    reply = get(client, "/api/nothing")
    assert reply.json() == {"error": "There is nothing at this address."}
    assert get(client, "/api/services").headers["cache-control"] == "no-store"


PAGE = {
    "slug": "domicile-certificate",
    "title": {"rendered": "Domicile &#038; Certificate"},
    "link": "https://ictadministration.gov.pk/domicile-certificate/",
    "modified": "2026-12-04T10:00:00",
    "content": {"rendered": """<style>a {color:#444}</style><p><a href="#"><img src="x"></a> &#8211; </p>
<p>Domicile Certificate is an essential document which proves that a person lives in the city. You may need it for a job or for a place at a university, and it can come from one city only.</p>
<h2>Step-by-Step Process</h2><ul><li style="list-style-type: none;"><ul><li>Collect documents</li><li>Visit the centre</li></ul></li></ul>
<h2 class="documents">Documents Required</h2><ul><li>Copy of CNIC</li><li><strong>Proof of residence</strong></li></ul>
<h3>Information Box</h3><p><strong>Fee</strong><br />Rs. 200/-</p><script>alert(1)</script>"""},
}


def test_converts_a_copied_page():
    text, service = to_document(PAGE, "2026-12-22")
    assert service == {
        "id": "domicile-certificate",
        "name": "Domicile & Certificate",
        "summary": "Domicile Certificate is an essential document which proves that a person lives in the city.",
        "requirements": ["Copy of CNIC", "Proof of residence"],
        "steps": ["Collect documents", "Visit the centre"],
        "guide": "domicile-certificate",
    }
    assert "## Step-by-Step Process\n\n- Collect documents\n- Visit the centre\n" in text
    assert "## Information Box\n\nFee\nRs. 200/-\n" in text
    assert "alert" not in text and "color" not in text and "\n–\n" not in text


def test_skips_a_page_with_almost_no_text():
    assert to_document({**PAGE, "content": {"rendered": "<p>Download the app.</p>"}}, "2026-12-22") == (None, None)


def test_copied_pages_replace_the_sample_library_but_keep_officer_documents(tmp_path):
    text, service = to_document(PAGE, "2026-12-22")
    (tmp_path / "domicile-certificate.md").write_text(text)
    (tmp_path / "services.json").write_text(json.dumps([service]))
    db = open_database(":memory:", fetched=tmp_path)
    with TestClient(create_app(db)) as client:
        assert [s["id"] for s in client.get("/api/services").json()["services"]] == ["domicile-certificate"]
        document = client.get("/api/documents/domicile-certificate").json()["document"]
        assert document["source"] == PAGE["link"] and document["fetched"] == "2026-12-22" and document["reviewed"] == "2026-12-04"
        assert client.get("/api/documents/birth-guide").status_code == 404
    assert count(db, "language = 'ur'") == 0
    assert count(db, "audience = 'internal'") == 6
    # Officer documents about made-up services lose the link; the one about domicile keeps it.
    assert count(db, "audience = 'internal' AND service_id IS NOT NULL") == 1
    db.close()


def test_the_built_site_is_served_with_security_headers(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from api.main import create_app

    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<p>page</p>")
    (tmp_path / "assets" / "app-1a2b.js").write_text("console.log(1)")
    (tmp_path.parent / "secret.txt").write_text("not public")
    monkeypatch.setenv("SITE_DIR", str(tmp_path))
    client = TestClient(create_app(open_database(":memory:", fetched=Path("no-fetched-pages"))))
    page = client.get("/requests/SA-DEMO-000001")
    assert page.text == "<p>page</p>" and "frame-ancestors 'none'" in page.headers["content-security-policy"]
    assert page.headers["cache-control"] == "no-store"
    assert client.get("/assets/app-1a2b.js").headers["cache-control"].endswith("immutable")
    assert "not public" not in client.get("/..%2Fsecret.txt").text
    assert client.get("/api/nothing-here").status_code == 404
    assert client.get("/api/services").headers["x-content-type-options"] == "nosniff"
