"""Persisted per-record run state, so a killed run resumes without redoing finished work."""

import json
import sqlite3
from pathlib import Path

STATES = ("pending", "submitted", "done", "failed")


class RunState:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS steps ("
            " record_id TEXT, step TEXT, status TEXT, job_id TEXT, output TEXT,"
            " PRIMARY KEY (record_id, step))"
        )

    def get(self, record_id: str, step: str) -> dict | None:
        row = self.db.execute(
            "SELECT status, job_id, output FROM steps WHERE record_id=? AND step=?",
            (record_id, step),
        ).fetchone()
        if not row:
            return None
        return {"status": row[0], "job_id": row[1], "output": json.loads(row[2] or "null")}

    def put(self, record_id: str, step: str, status: str, job_id=None, output=None):
        assert status in STATES
        self.db.execute(
            "INSERT OR REPLACE INTO steps VALUES (?,?,?,?,?)",
            (record_id, step, status, job_id, json.dumps(output)),
        )
        self.db.commit()

    def is_done(self, record_id: str, step: str) -> bool:
        s = self.get(record_id, step)
        return bool(s and s["status"] == "done")
