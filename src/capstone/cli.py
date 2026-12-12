import json
from pathlib import Path

import typer
from dotenv import load_dotenv

from capstone.backends import MockBackend, NebiusBackend, SimulatedCrash
from capstone.config import Settings
from capstone.eval.golden import compare, export_for_labelling
from capstone.llm import MockLLM, OpenAILLM
from capstone.obs.report import build_report, to_markdown, write_report
from capstone.obs.trace import Tracer
from capstone.pipeline import run_batch
from capstone.records import load_records
from capstone.state import RunState
from capstone.storage import LocalStorage, S3Storage
from capstone.tools import ToolContext

app = typer.Typer(help="Research paper explainer agent", no_args_is_help=True)
S = Settings()


def _paths(run_id: str):
    return (Path(S.state_dir) / f"{run_id}.db", Path(S.state_dir) / f"{run_id}.trace.jsonl")


@app.command()
def run(
    records: str = "data/records.jsonl",
    run_id: str = "dev",
    limit: int = typer.Option(None, help="Only the first N records"),
    backend: str = typer.Option("mock", help="mock | nebius"),
    llm: str = typer.Option("mock", help="mock | openai (any OpenAI-compatible API)"),
    storage: str = typer.Option("local", help="local | s3"),
    workers: int = 10,
    kill_after: int = typer.Option(None, help="Mock only: simulate a kill after N GPU submits"),
):
    """Run, or resume, a batch: records in, media out. Re-running the same run-id resumes."""
    load_dotenv()
    recs = load_records(records, limit)
    db, trace = _paths(run_id)
    out = Path(S.output_dir) / run_id
    be = (
        MockBackend(out / "gpu", crash_after_submits=kill_after)
        if backend == "mock"
        else NebiusBackend()
    )
    ctx = ToolContext(
        run_id=run_id,
        backend=be,
        llm=MockLLM() if llm == "mock" else OpenAILLM(),
        state=RunState(db),
        tracer=Tracer(trace),
        storage=LocalStorage(out / "bucket") if storage == "local" else S3Storage(),
    )
    try:
        run_batch(ctx, recs, workers=workers)
    except SimulatedCrash as e:
        typer.echo(f"Run killed: {e}. Re-run the same command without --kill-after to resume.")
        raise typer.Exit(1) from None
    typer.echo(
        f"Run {run_id} finished: {len(recs)} records. See `capstone report --run-id {run_id}`."
    )


@app.command()
def report(run_id: str = "dev", records: str = "data/records.jsonl", limit: int = None):
    """SLO pass/fail, cost per accepted asset and go/no-go for a run."""
    db, trace = _paths(run_id)
    n = len(load_records(records, limit))
    rep = build_report(RunState(db).all(), Tracer(trace).load(), n, S.slo)
    path = write_report(run_id, rep, S.reports_dir)
    typer.echo(to_markdown(run_id, rep))
    typer.echo(f"Written to {path}")


@app.command("eval-export")
def eval_export(run_id: str = "dev", out: str = "data/golden.jsonl", n: int = 20):
    """Export narrations from a run for hand labelling (faithful | unfaithful)."""
    db, _ = _paths(run_id)
    k = export_for_labelling(RunState(db).all(), out, n)
    typer.echo(f"Wrote {k} narrations to {out}. Fill in each `label`, then run `capstone eval`.")


@app.command("eval")
def eval_cmd(
    golden: str = "data/golden.jsonl",
    records: str = "data/records.jsonl",
    llm: str = typer.Option("mock", help="Judge to evaluate: mock | openai"),
):
    """Compare the judge's verdicts with the human labels."""
    load_dotenv()
    abstracts = {r["id"]: r["abstract"] for r in load_records(records)}
    rows = [json.loads(line) for line in open(golden) if line.strip()]
    judge = (MockLLM() if llm == "mock" else OpenAILLM()).judge_narration
    typer.echo(json.dumps(compare(rows, abstracts, judge), indent=2))


if __name__ == "__main__":
    app()
