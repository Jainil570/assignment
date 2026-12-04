"""Audit log: every Recon evaluation is recorded in SQLite.

Request text is stored *after* Safety-layer redaction, so credential-shaped values never reach disk.
"""

import json
from datetime import datetime, timezone
from typing import Any

from app.core.database import Database
from app.harness.decision import Evaluation

JSON_FIELDS = ("relevant_policies", "findings", "recommended_actions", "clarifying_questions", "classifier", "safety")


class AuditService:
    def __init__(self, db: Database):
        self.db = db

    def record(self, *, mode: str, channel: str, user_name: str | None, request: str, context: str | None,
               evaluation: Evaluation, response: str | None, response_source: str, provider: str,
               model: str | None) -> None:
        ev = evaluation.model_dump(mode="json")
        row = {
            "id": evaluation.evaluation_id,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "mode": mode,
            "channel": channel,
            "user_name": user_name,
            "request": request,
            "context": context,
            "decision": evaluation.decision.value,
            "risk_level": evaluation.risk_level.value,
            "explanation": evaluation.explanation,
            "response": response,
            "response_source": response_source,
            "policy_coverage": evaluation.policy_coverage,
            "provider": provider,
            "model": model,
            **{f: json.dumps(ev[f]) for f in JSON_FIELDS},
        }
        cols = ", ".join(row)
        marks = ", ".join(f":{k}" for k in row)
        with self.db.connect() as conn:
            conn.execute(f"INSERT INTO interactions ({cols}) VALUES ({marks})", row)

    @staticmethod
    def _decode(row: Any) -> dict:
        data = dict(row)
        for f in JSON_FIELDS:
            data[f] = json.loads(data[f])
        return data

    def list(self, limit: int = 50, offset: int = 0, decision: str | None = None) -> tuple[list[dict], int]:
        where, params = ("WHERE decision = ?", [decision]) if decision else ("", [])
        with self.db.connect() as conn:
            total = conn.execute(f"SELECT COUNT(*) FROM interactions {where}", params).fetchone()[0]
            rows = conn.execute(
                f"SELECT * FROM interactions {where} ORDER BY created_at DESC LIMIT ? OFFSET ?",
                [*params, limit, offset],
            ).fetchall()
        return [self._decode(r) for r in rows], total

    def get(self, interaction_id: str) -> dict | None:
        with self.db.connect() as conn:
            row = conn.execute("SELECT * FROM interactions WHERE id = ?", (interaction_id,)).fetchone()
        return self._decode(row) if row else None

    def counts(self) -> dict[str, int]:
        with self.db.connect() as conn:
            rows = conn.execute("SELECT decision, COUNT(*) FROM interactions GROUP BY decision").fetchall()
        counts = {"ALLOW": 0, "WARN": 0, "BLOCK": 0}
        counts.update({r[0]: r[1] for r in rows})
        return counts
