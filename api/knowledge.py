import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FOLDER = ROOT / "knowledge"
FETCHED = FOLDER / "icta"


def parse_document(doc_id, text):
    """Reads a document file: `key: value` lines between `---` marks, then `## ` sections."""
    _, header, body = re.split(r"^---$", text.replace("\r\n", "\n"), maxsplit=2, flags=re.M)
    fields = {}
    for line in header.strip().split("\n"):
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip()
    sections = []
    for section in re.split(r"^## ", body, flags=re.M)[1:]:
        heading, _, rest = section.partition("\n")
        sections.append({"heading": heading.strip(), "body": rest.strip()})
    if not sections or any(not s["body"] for s in sections):
        raise ValueError(f"{doc_id}: a section is empty or missing")
    return {"id": doc_id, **fields, "sections": sections}


def read_folder(folder):
    documents = [parse_document(path.stem, path.read_text("utf8")) for path in sorted(folder.glob("*.md"))]
    return documents, json.loads((folder / "services.json").read_text("utf8"))


def read_knowledge(fetched=FETCHED):
    """The made-up sample library, or, once `npm run fetch-knowledge` has run, the copied public pages.

    Officer-only documents are always the made-up ones; real internal guidance is never copied.
    """
    documents, services = read_folder(FOLDER)
    if not (fetched / "services.json").exists():
        return documents, services
    public, services = read_folder(fetched)
    ids = {service["id"] for service in services}
    internal = [{**d, "service": d.get("service") if d.get("service") in ids else None} for d in documents if d["audience"] == "internal"]
    return public + internal, services
