import typer

app = typer.Typer(help="Media agent capstone")


@app.command()
def run(records: str = "data/records.sample.jsonl", run_id: str = "dev"):
    """Run (or resume) a batch: records in, media out."""
    typer.echo(f"TODO: run {run_id} over {records}")


@app.command()
def report(run_id: str = "dev"):
    """Print SLO pass/fail and cost per accepted asset for a run."""
    typer.echo(f"TODO: report for {run_id}")


if __name__ == "__main__":
    app()
