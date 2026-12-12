import pytest

from capstone.backends import MockBackend, SimulatedCrash
from capstone.llm import MockLLM
from capstone.obs.report import build_report
from capstone.obs.trace import Tracer
from capstone.pipeline import run_batch
from capstone.records import load_records, video_sample
from capstone.state import RunState
from capstone.storage import LocalStorage
from capstone.tools import ToolContext

RECORDS = "data/records.jsonl"


def make_ctx(tmp_path, backend):
    return ToolContext(
        run_id="t",
        backend=backend,
        llm=MockLLM(),
        state=RunState(tmp_path / "t.db"),
        tracer=Tracer(tmp_path / "t.trace.jsonl"),
        storage=LocalStorage(tmp_path / "bucket"),
    )


def test_full_mock_run(tmp_path):
    recs = load_records(RECORDS, 20)
    be = MockBackend(tmp_path / "gpu", polls_to_finish=3)
    ctx = make_ctx(tmp_path, be)
    run_batch(ctx, recs, workers=4)
    rows = ctx.state.all()
    done = [r for r in rows if r["status"] == "done" and r["step"] != "plan"]
    plans_ok = sum(1 for r in rows if r["step"] == "plan" and r["status"] == "done")
    assert len([d for d in done if d["step"] == "image"]) == plans_ok
    assert all((tmp_path / "bucket" / "t").exists() for _ in [0])
    rep = build_report(rows, ctx.tracer.load(), len(recs))
    assert rep["assets_accepted"] == len(done)
    assert rep["cost"]["total_usd"] > 0


def test_killed_run_resumes_without_redoing_work(tmp_path):
    recs = load_records(RECORDS, 10)
    first = MockBackend(tmp_path / "gpu", crash_after_submits=7)
    with pytest.raises(SimulatedCrash):
        run_batch(make_ctx(tmp_path, first), recs, workers=1)
    finished = {
        (r["record_id"], r["step"])
        for r in RunState(tmp_path / "t.db").all()
        if r["status"] == "done" and r["step"] != "plan"
    }
    assert finished, "some work should have finished before the kill"

    jobs_before = len(first.jobs)
    second = MockBackend(tmp_path / "gpu")  # new process; reloads the service's jobs
    ctx = make_ctx(tmp_path, second)
    run_batch(ctx, recs, workers=1)
    new_jobs = list(second.jobs.values())[jobs_before:]
    # Mock record ids have "." replaced by "_" in job names
    resubmitted = {(j["name"].split("-")[2].replace("_", "."), j["role"]) for j in new_jobs}
    assert not (resubmitted & finished), "a finished step was submitted again"
    assert all(j["name"].endswith("-0") for j in new_jobs), "no step should need a retry"
    skips = [s for s in ctx.tracer.load() if s.get("status") == "resumed_skip"]
    assert len(skips) >= len(finished)


def test_failed_job_is_retried(tmp_path):
    recs = load_records(RECORDS, 1)
    rid = recs[0]["id"].replace(".", "_")
    be = MockBackend(tmp_path / "gpu", fail_names={f"cap-t-{rid}-image-0"})
    ctx = make_ctx(tmp_path, be)
    run_batch(ctx, recs, workers=1)
    st = ctx.state.get(recs[0]["id"], "image")
    if ctx.state.get(recs[0]["id"], "plan")["status"] == "done":
        assert st["status"] == "done" and st["attempt"] == 1


def test_video_sample_is_deterministic():
    recs = load_records(RECORDS)
    assert video_sample(recs) == video_sample(list(reversed(recs)))
    assert len(video_sample(recs)) == 10
