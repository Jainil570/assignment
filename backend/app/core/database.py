"""SQLite storage for the audit log. Deliberately minimal: one table, stdlib sqlite3."""

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

SCHEMA = """
CREATE TABLE IF NOT EXISTS interactions (
    id                   TEXT PRIMARY KEY,
    created_at           TEXT NOT NULL,
    mode                 TEXT NOT NULL,          -- chat | evaluate
    channel              TEXT NOT NULL,          -- api | mcp
    user_name            TEXT,
    request              TEXT NOT NULL,          -- redacted by the safety layer
    context              TEXT,
    decision             TEXT NOT NULL,
    risk_level           TEXT NOT NULL,
    explanation          TEXT NOT NULL,
    response             TEXT,
    response_source      TEXT,                   -- llm | mock | fallback | none
    policy_coverage      TEXT NOT NULL,
    relevant_policies    TEXT NOT NULL,          -- JSON
    findings             TEXT NOT NULL,          -- JSON
    recommended_actions  TEXT NOT NULL,          -- JSON
    clarifying_questions TEXT NOT NULL,          -- JSON
    classifier           TEXT NOT NULL,          -- JSON
    safety               TEXT NOT NULL,          -- JSON
    provider             TEXT NOT NULL,
    model                TEXT
);
CREATE INDEX IF NOT EXISTS idx_interactions_created ON interactions(created_at DESC);
"""


class Database:
    def __init__(self, path: Path | str):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as conn:
            conn.executescript(SCHEMA)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()
