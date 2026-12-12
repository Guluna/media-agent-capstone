"""Agent tools. Each is a plain function over a ToolContext, so it can be called by the
orchestrator or registered as a tool on an LLM agent (pydantic-ai) without changes."""

import time
from dataclasses import dataclass, field

from capstone.backends import GPUBackend
from capstone.llm import LLM
from capstone.obs.trace import Tracer
from capstone.state import RunState, job_name
from capstone.storage import Storage


@dataclass
class ToolContext:
    run_id: str
    backend: GPUBackend
    llm: LLM
    state: RunState
    tracer: Tracer
    storage: Storage
    poll_interval: float = 0.0
    poll_timeout: float = 3600.0
    extra: dict = field(default_factory=dict)


def submit_gpu_job(
    ctx: ToolContext, record_id: str, role: str, payload: dict, attempt: int = 0
) -> str:
    """Submit (or recover) the GPU job for one asset and return its job ID. Idempotent across restarts."""
    step = role
    name = job_name(ctx.run_id, record_id, step, attempt)
    st = ctx.state.get(record_id, step)
    if st and st["status"] == "submitted" and st["attempt"] == attempt:
        return st["job_id"]
    if st and st["status"] == "intent" and st["attempt"] == attempt:
        found = ctx.backend.find_by_name(name)
        if found:
            ctx.state.put(record_id, step, "submitted", job_id=found, attempt=attempt)
            return found
    ctx.state.put(record_id, step, "intent", attempt=attempt)
    job_id = ctx.backend.submit(role, name, payload)
    ctx.state.put(record_id, step, "submitted", job_id=job_id, attempt=attempt)
    return job_id


def get_job_status(ctx: ToolContext, job_id: str) -> tuple[str, dict | None]:
    """Return (running | completed | failed | not_found, result)."""
    return ctx.backend.status(job_id)


def wait_for_job(ctx: ToolContext, job_id: str) -> tuple[str, dict | None, int]:
    """Poll a job until it finishes. Returns (status, result, polls)."""
    deadline = time.time() + ctx.poll_timeout
    polls = 0
    while True:
        status, result = get_job_status(ctx, job_id)
        polls += 1
        if status != "running" or time.time() > deadline:
            return status, result, polls
        time.sleep(ctx.poll_interval)


def judge_narration(ctx: ToolContext, abstract: str, narration: str) -> dict:
    """Faithfulness check: every narration sentence must be supported by the abstract."""
    return ctx.llm.judge_narration(abstract, narration)


def judge_image(ctx: ToolContext, path: str, prompt: str) -> dict:
    """Cover check (no readable text, matches prompt). Placeholder until a VLM judge is wired in."""
    return {"verdict": "pass", "reason": "no VLM judge configured"}
