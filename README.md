# Media Agent Capstone

Capstone project for the DataTalks.Club course
[Production AI Agents for Generative Media](https://github.com/DataTalksClub/production-ai-agents-for-media-generation)
(Standard track). Attempt 1 due **15 Jan 2027**.

> Status: scaffold. The problem, records and models are still being chosen — see
> [docs/proposal.md](docs/proposal.md).

## Problem

TODO: who needs the media, what each run produces, and what it helps them do.

## Architecture

```
records (JSONL) → planner agent (LLM) → GPU tools (image / audio / video Jobs)
                → judge → object storage (S3) → traces, metrics, SLO + cost report
```

| Path | What lives there |
|---|---|
| `data/` | Input records (`id` + fields). 100 for image/audio, 10 for video |
| `src/capstone/tools/` | Agent tools that submit and poll GPU work (≥ 2 tools) |
| `src/capstone/jobs/` | Nebius Serverless Job / Endpoint workers for each GPU model |
| `src/capstone/state.py` | Persisted per-record state (job IDs, status) for resume |
| `src/capstone/eval/` | Golden set, human labels, judge vs. labels, quality baseline |
| `src/capstone/obs/` | Per-record traces, success rate, p95 time, cost per accepted asset |
| `reports/` | Cost report, SLO pass/fail, go/no-go call |

## Requirements checklist (peer-review rubric)

- [ ] Problem description
- [ ] System: records in, media out on Nebius Serverless AI, full batch
- [ ] Agent with ≥ 2 tools orchestrating async GPU jobs (job IDs, persisted state)
- [ ] Image generation → object storage
- [ ] Audio generation → object storage
- [ ] Video generation → object storage
- [ ] Cost report with per-asset breakdown
- [ ] Reliability: killed run resumes without redoing finished work
- [ ] Observability: per-record trace, metrics, logs, dashboard
- [ ] Reproducibility: pinned versions, prompts, inputs; OpenAI- and S3-compatible
- [ ] Presentation: clear write-up, how to run, results

## Run

```bash
uv sync --extra dev
cp .env.example .env   # fill in Nebius + S3 credentials
uv run capstone run --records data/records.sample.jsonl --run-id dev
uv run capstone report --run-id dev
uv run pytest
```

## License

MIT
