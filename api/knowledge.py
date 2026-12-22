import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FOLDER = ROOT / "knowledge"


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


def read_knowledge():
    documents = [parse_document(path.stem, path.read_text("utf8")) for path in sorted(FOLDER.glob("*.md"))]
    services = json.loads((FOLDER / "services.json").read_text("utf8"))
    return documents, services
