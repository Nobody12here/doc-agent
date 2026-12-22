import json

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from .sessions import current_user

router = APIRouter()


def audiences_for(user):
    """What a visitor may read. Internal documents are for signed-in officers only."""
    return json.dumps(["public", "internal"] if user and user["role"] == "officer" else ["public"])


@router.get("/api/services")
async def list_services(request: Request):
    rows = request.app.state.db.execute(
        """SELECT services.id, services.name, services.summary, documents.source
           FROM services JOIN documents ON documents.id = guide_id ORDER BY position"""
    )
    return {"services": [dict(row) for row in rows]}


@router.get("/api/services/{service_id}")
async def read_service(service_id: str, request: Request, user=Depends(current_user)):
    db = request.app.state.db
    service = db.execute(
        """SELECT services.*, documents.title AS guide_title, documents.reviewed, documents.publisher,
                  documents.source, documents.fetched
           FROM services JOIN documents ON documents.id = guide_id WHERE services.id = ?""",
        (service_id,),
    ).fetchone()
    if not service:
        return JSONResponse({"error": "This service is not in the sample catalogue."}, status_code=404)
    documents = db.execute(
        """SELECT id, title, language, audience, reviewed FROM documents
           WHERE service_id = ? AND audience IN (SELECT value FROM json_each(?)) ORDER BY audience DESC, language, title""",
        (service_id, audiences_for(user)),
    )
    return {
        "service": {
            "id": service["id"],
            "name": service["name"],
            "summary": service["summary"],
            "publisher": service["publisher"],
            "reviewed": service["reviewed"],
            "source": service["source"],
            "fetched": service["fetched"],
            "guide": {"id": service["guide_id"], "title": service["guide_title"]},
            "requirements": json.loads(service["requirements"]),
            "steps": json.loads(service["steps"]),
            "documents": [dict(row) for row in documents],
        }
    }


@router.get("/api/documents/{document_id}")
async def read_document(document_id: str, request: Request, user=Depends(current_user)):
    db = request.app.state.db
    document = db.execute(
        """SELECT documents.*, services.name AS service_name FROM documents LEFT JOIN services ON services.id = service_id
           WHERE documents.id = ? AND audience IN (SELECT value FROM json_each(?))""",
        (document_id, audiences_for(user)),
    ).fetchone()
    # Same answer for a missing and a hidden document, so its existence is not given away.
    if not document:
        return JSONResponse({"error": "This document is not in the sample library."}, status_code=404)
    sections = db.execute("SELECT heading, body FROM sections WHERE document_id = ? ORDER BY position", (document_id,))
    return {
        "document": {
            **{key: document[key] for key in ("id", "title", "publisher", "language", "audience", "reviewed", "source", "fetched")},
            "service": document["service_id"] and {"id": document["service_id"], "name": document["service_name"]},
            "sections": [dict(row) for row in sections],
        }
    }
