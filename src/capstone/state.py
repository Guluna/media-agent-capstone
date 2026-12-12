"""Persisted per-(record, step) state, so a killed run resumes without redoing finished work.

Async steps follow the course's ticket pattern:
  intent (written before submit) -> submitted (job_id saved right after) -> done | failed.
On resume: done is skipped, submitted is re-polled by job_id, intent is probed by its
deterministic job name before anything is resubmitted.
"""

import json
import sqlite3
import threading
from pathlib import Path

STATES = ("intent", "submitted", "done", "failed")


def job_name(run_id: str, record_id: str, step: str, attempt: int = 0) -> str:
    return f"cap-{run_id}-{record_id}-{step}-{attempt}".replace(".", "_")


class RunState:
    def __init__(self, path: str | Path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS steps ("
            " record_id TEXT, step TEXT, status TEXT, job_id TEXT, attempt INTEGER,"
            " output TEXT, PRIMARY KEY (record_id, step))"
        )
        self.db.commit()

    def get(self, record_id: str, step: str) -> dict | None:
        with self._lock:
            row = self.db.execute(
                "SELECT status, job_id, attempt, output FROM steps WHERE record_id=? AND step=?",
                (record_id, step),
            ).fetchone()
        if not row:
            return None
        return {
            "status": row[0],
            "job_id": row[1],
            "attempt": row[2] or 0,
            "output": json.loads(row[3] or "null"),
        }

    def put(self, record_id: str, step: str, status: str, job_id=None, output=None, attempt=0):
        if status not in STATES:
            raise ValueError(status)
        with self._lock:
            self.db.execute(
                "INSERT OR REPLACE INTO steps VALUES (?,?,?,?,?,?)",
                (record_id, step, status, job_id, attempt, json.dumps(output)),
            )
            self.db.commit()

    def is_done(self, record_id: str, step: str) -> bool:
        s = self.get(record_id, step)
        return bool(s and s["status"] == "done")

    def all(self) -> list[dict]:
        with self._lock:
            rows = self.db.execute(
                "SELECT record_id, step, status, job_id, attempt, output FROM steps"
            ).fetchall()
        return [
            {
                "record_id": r[0],
                "step": r[1],
                "status": r[2],
                "job_id": r[3],
                "attempt": r[4],
                "output": json.loads(r[5] or "null"),
            }
            for r in rows
        ]
