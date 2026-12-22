import json
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from .knowledge import FETCHED, ROOT, read_knowledge
from .passwords import hash_password
from .requests import SCHEMA as REQUEST_SCHEMA
from .requests import add_demo_records

SCHEMA = """
  CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('citizen', 'officer')),
    password_hash TEXT NOT NULL
  ) STRICT;
  CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    expires_at INTEGER NOT NULL
  ) STRICT;
  CREATE TABLE IF NOT EXISTS conversations (
    id TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    updated_at INTEGER NOT NULL
  ) STRICT;
  CREATE TABLE IF NOT EXISTS exchanges (
    conversation_id TEXT NOT NULL REFERENCES conversations (id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    activity TEXT NOT NULL,
    created_at INTEGER NOT NULL,
    PRIMARY KEY (conversation_id, position)
  ) STRICT;
  -- Every tool the assistant calls: who asked, what it was given, what happened.
  CREATE TABLE IF NOT EXISTS tool_calls (
    id INTEGER PRIMARY KEY,
    conversation_id TEXT NOT NULL,
    user_id INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    tool TEXT NOT NULL,
    input TEXT NOT NULL,
    outcome TEXT NOT NULL,
    created_at INTEGER NOT NULL
  ) STRICT;
"""

# Rebuilt on every start from knowledge/, so these are dropped and made again.
CONTENT_TABLES = [statement.strip() for statement in """
  CREATE TABLE services (
    id TEXT PRIMARY KEY,
    position INTEGER NOT NULL,
    name TEXT NOT NULL,
    summary TEXT NOT NULL,
    requirements TEXT NOT NULL,
    steps TEXT NOT NULL,
    guide_id TEXT NOT NULL REFERENCES documents (id) DEFERRABLE INITIALLY DEFERRED
  ) STRICT;
  CREATE TABLE documents (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    publisher TEXT NOT NULL,
    language TEXT NOT NULL CHECK (language IN ('en', 'ur')),
    audience TEXT NOT NULL CHECK (audience IN ('public', 'internal')),
    service_id TEXT REFERENCES services (id) DEFERRABLE INITIALLY DEFERRED,
    reviewed TEXT NOT NULL,
    source TEXT,
    fetched TEXT
  ) STRICT;
  CREATE TABLE sections (
    document_id TEXT NOT NULL REFERENCES documents (id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    heading TEXT NOT NULL,
    body TEXT NOT NULL,
    PRIMARY KEY (document_id, position)
  ) STRICT;
  CREATE VIRTUAL TABLE passages USING fts5(
    passage_id UNINDEXED, document_id UNINDEXED, title, heading, text, tokenize = 'unicode61 remove_diacritics 2'
  );
""".split(";") if statement.strip()]

# Public on purpose: the sign-in page shows these so a visitor can try both roles.
DEMO_ACCOUNTS = json.loads((ROOT / "shared" / "demo-accounts.json").read_text("utf8"))


def split_passages(body, limit=80):
    """Cuts a section into passages of about `limit` words, so the embedding model reads all of each one."""
    pieces = []
    for block in body.split("\n\n"):
        for line in block.split("\n") if len(block.split()) > limit else [block]:
            pieces += re.split(r"(?<=[.!?])\s+", line) if len(line.split()) > limit else [line]
    passages, current = [], []
    for piece in pieces:
        if current and len(" ".join(current + [piece]).split()) > limit:
            passages.append("\n\n".join(current))
            current = []
        current.append(piece)
    return passages + ["\n\n".join(current)]


@contextmanager
def transaction(db):
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
    except BaseException:
        db.execute("ROLLBACK")
        raise
    db.execute("COMMIT")


def load_knowledge(db, fetched=FETCHED):
    """The files in knowledge/ are the source of truth, so every start replaces what the database holds."""
    documents, services = read_knowledge(fetched)
    with transaction(db):
        for table in ("passages", "sections", "services", "documents"):
            db.execute(f"DROP TABLE IF EXISTS {table}")
        for statement in CONTENT_TABLES:
            db.execute(statement)
        db.executemany(
            "INSERT INTO services VALUES (?, ?, ?, ?, ?, ?, ?)",
            [(s["id"], i, s["name"], s["summary"], json.dumps(s["requirements"]), json.dumps(s["steps"]), s["guide"])
             for i, s in enumerate(services)],
        )
        for d in documents:
            db.execute(
                "INSERT INTO documents VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (d["id"], d["title"], d.get("publisher", "Sahulat demo library"), d["language"], d["audience"],
                 d.get("service"), d["reviewed"], d.get("source"), d.get("fetched")),
            )
            db.executemany(
                "INSERT INTO sections VALUES (?, ?, ?, ?)",
                [(d["id"], i + 1, s["heading"], s["body"]) for i, s in enumerate(d["sections"])],
            )
            db.executemany(
                "INSERT INTO passages VALUES (?, ?, ?, ?, ?)",
                [(f"{d['id']}:{i + 1}.{n + 1}", d["id"], d["title"], s["heading"], text)
                 for i, s in enumerate(d["sections"]) for n, text in enumerate(split_passages(s["body"]))],
            )


def add_demo_accounts(db):
    with transaction(db):
        db.executemany(
            "INSERT INTO users (username, name, role, password_hash) VALUES (?, ?, ?, ?) ON CONFLICT (username) DO NOTHING",
            [(a["username"], a["name"], a["role"], hash_password(a["password"])) for a in DEMO_ACCOUNTS],
        )


def open_database(path, fetched=FETCHED):
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    # shortcut: one shared connection used from the event loop; fine for a demo, use a pool if traffic grows.
    db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(SCHEMA + REQUEST_SCHEMA)
    load_knowledge(db, fetched)
    add_demo_accounts(db)
    add_demo_records(db)
    return db
