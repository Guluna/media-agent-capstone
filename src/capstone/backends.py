"""GPU backends. MockBackend runs everything locally with no credits; NebiusBackend is the real one."""

import hashlib
import json
import threading
from pathlib import Path
from typing import Protocol

from capstone.config import ASSET_EXT, GEN_SECONDS, MODELS

# status() returns one of: running, completed, failed, not_found


class GPUBackend(Protocol):
    def submit(self, role: str, name: str, payload: dict) -> str: ...
    def status(self, job_id: str) -> tuple[str, dict | None]: ...
    def find_by_name(self, name: str) -> str | None: ...


class SimulatedCrash(RuntimeError):
    """Raised by MockBackend to simulate the process being killed mid-run."""


class MockBackend:
    """Deterministic stand-in for Nebius Jobs: writes placeholder assets, reports baseline GPU times.

    polls_to_finish makes jobs look long-running; crash_after_submits simulates a killed run.
    Jobs are saved to jobs.json, so like the real service they outlive a killed client process.
    """

    def __init__(
        self,
        out_dir: str | Path,
        polls_to_finish: int = 1,
        crash_after_submits: int | None = None,
        fail_names: set[str] | None = None,
    ):
        self.out_dir = Path(out_dir)
        self.polls_to_finish = polls_to_finish
        self.crash_after_submits = crash_after_submits
        self.fail_names = fail_names or set()
        self.db = self.out_dir / "jobs.json"
        saved = json.loads(self.db.read_text()) if self.db.exists() else {}
        self.jobs: dict[str, dict] = saved.get("jobs", {})
        self.by_name: dict[str, str] = saved.get("by_name", {})
        self.submit_count = 0  # submits made by this process
        self._lock = threading.Lock()

    def _save(self):
        self.db.parent.mkdir(parents=True, exist_ok=True)
        self.db.write_text(json.dumps({"jobs": self.jobs, "by_name": self.by_name}))

    def submit(self, role: str, name: str, payload: dict) -> str:
        with self._lock:
            if (
                self.crash_after_submits is not None
                and self.submit_count >= self.crash_after_submits
            ):
                raise SimulatedCrash(f"killed before submitting {name}")
            self.submit_count += 1
            job_id = "job-" + hashlib.sha1(name.encode()).hexdigest()[:12]
            self.jobs[job_id] = {"role": role, "name": name, "payload": payload, "polls": 0}
            self.by_name[name] = job_id
            self._save()
            return job_id

    def status(self, job_id: str) -> tuple[str, dict | None]:
        with self._lock:
            job = self.jobs.get(job_id)
            if job is None:
                return "not_found", None
            job["polls"] += 1
            self._save()
            if job["polls"] < self.polls_to_finish:
                return "running", None
            if job["name"] in self.fail_names:
                return "failed", {"error": "mock failure"}
            role = job["role"]
            path = self.out_dir / f"{job['name']}.{ASSET_EXT[role]}"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"mock {role} for {job['payload'].get('prompt', '')[:200]}\n")
            return "completed", {
                "path": str(path),
                "gpu_seconds": GEN_SECONDS[role],
                "elapsed_seconds": GEN_SECONDS[role],
                "model": MODELS[role],
            }

    def find_by_name(self, name: str) -> str | None:
        return self.by_name.get(name)


class NebiusBackend:
    """Submits each asset as a Nebius Serverless AI Job. Wire up once credits arrive (Module 1/3 code)."""

    def __init__(self, **kwargs):
        raise NotImplementedError(
            "NebiusBackend: fill in with nebius-serverless Jobs once credits arrive"
        )
