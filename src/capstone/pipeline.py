"""The agent's run loop: records in, media out, resumable at every step."""

import threading
from concurrent.futures import ThreadPoolExecutor

from capstone.config import ASSET_EXT, MAX_RETRIES
from capstone.records import video_sample
from capstone.tools import ToolContext, judge_image, judge_narration, submit_gpu_job, wait_for_job


def plan_record(ctx: ToolContext, record: dict) -> dict | None:
    """Plan the explainer and gate it on the faithfulness judge (re-plan up to MAX_RETRIES)."""
    rid = record["id"]
    st = ctx.state.get(rid, "plan")
    if st and st["status"] in ("done", "failed"):
        ctx.tracer.emit(record_id=rid, step="plan", status="resumed_skip")
        return st["output"]["plan"] if st["status"] == "done" else None
    feedback = ""
    for attempt in range(MAX_RETRIES + 1):
        with ctx.tracer.span(rid, "plan", attempt=attempt) as sp:
            plan = ctx.llm.plan(record, feedback)
            verdict = judge_narration(ctx, record["abstract"], plan["narration"])
            sp["verdict"] = verdict["verdict"]
            sp["unsupported"] = len(verdict.get("unsupported", []))
            if verdict["verdict"] == "faithful":
                ctx.state.put(
                    rid, "plan", "done", output={"plan": plan, "judge": verdict}, attempt=attempt
                )
                return plan
            sp["status"] = "rejected"
            sp["reason"] = "unsupported sentences in narration"
            feedback = " | ".join(verdict.get("unsupported", []))
    ctx.state.put(
        rid, "plan", "failed", output={"plan": plan, "judge": verdict}, attempt=MAX_RETRIES
    )
    return None


def generate_asset(ctx: ToolContext, record_id: str, role: str, payload: dict) -> dict | None:
    """Run one GPU asset through submit -> poll -> judge -> store, with retries and resume."""
    st = ctx.state.get(record_id, role)
    if st and st["status"] in ("done", "failed"):
        ctx.tracer.emit(record_id=record_id, step=role, status="resumed_skip")
        return st["output"] if st["status"] == "done" else None
    start_attempt = st["attempt"] if st else 0
    for attempt in range(start_attempt, MAX_RETRIES + 1):
        with ctx.tracer.span(record_id, role, attempt=attempt) as sp:
            resumed = bool(
                st and st["status"] in ("intent", "submitted") and st["attempt"] == attempt
            )
            job_id = submit_gpu_job(ctx, record_id, role, payload, attempt)
            sp.update(job_id=job_id, resumed_job=resumed)
            status, result, polls = wait_for_job(ctx, job_id)
            sp["polls"] = polls
            if status != "completed":
                sp.update(status="job_" + status, reason=(result or {}).get("error", status))
                continue
            sp["gpu_seconds"] = result["gpu_seconds"]
            sp["asset_seconds"] = result.get("elapsed_seconds", result["gpu_seconds"])
            if role == "image":
                v = judge_image(ctx, result["path"], payload["prompt"])
                if v["verdict"] != "pass":
                    sp.update(status="rejected", reason=v["reason"])
                    continue
            key = f"{ctx.run_id}/{record_id}/{role}.{ASSET_EXT[role]}"
            uri = ctx.storage.put_file(result["path"], key)
            out = {
                "uri": uri,
                "gpu_seconds": result["gpu_seconds"],
                "asset_seconds": sp["asset_seconds"],
                "model": result.get("model"),
            }
            ctx.state.put(record_id, role, "done", job_id=job_id, output=out, attempt=attempt)
            sp["uri"] = uri
            return out
    ctx.state.put(record_id, role, "failed", attempt=MAX_RETRIES)
    return None


def process_record(
    ctx: ToolContext, record: dict, with_video: bool, stop: threading.Event | None = None
) -> None:
    if stop and stop.is_set():
        return
    try:
        _process_record(ctx, record, with_video)
    except BaseException:
        if stop:
            stop.set()  # like a killed process: no further records start
        raise


def _process_record(ctx: ToolContext, record: dict, with_video: bool) -> None:
    plan = plan_record(ctx, record)
    if plan is None:
        return
    rid = record["id"]
    cover = generate_asset(ctx, rid, "image", {"prompt": plan["image_prompt"]})
    generate_asset(ctx, rid, "speech", {"prompt": plan["narration"], "voice": "af_heart"})
    if with_video and cover:
        generate_asset(
            ctx, rid, "video", {"prompt": plan["motion_prompt"], "image_uri": cover["uri"]}
        )


def run_batch(ctx: ToolContext, records: list[dict], workers: int = 10) -> None:
    """Fan records out over workers. Any worker exception (e.g. a kill) propagates."""
    video_ids = video_sample(records)
    stop = threading.Event()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(process_record, ctx, r, r["id"] in video_ids, stop) for r in records]
        errors = [f.exception() for f in futures if f.exception()]
    if errors:
        raise errors[0]
