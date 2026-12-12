# Media Agent Capstone

Capstone project for the DataTalks.Club course
[Production AI Agents for Generative Media](https://github.com/DataTalksClub/production-ai-agents-for-media-generation)
(Standard track). Attempt 1 due **15 Jan 2027**.

> Status: proposal done; agent pipeline, resume, tracing, SLO/cost report and eval run end to end
> with mock GPUs ([sample report](reports/mock-demo.md)). Next: wire in Nebius once credits arrive.
> See [docs/proposal.md](docs/proposal.md).

## Problem: research paper explainers

Students and researchers can't keep up with new arXiv papers. For each paper this agent makes a
cover illustration, a 45-second spoken summary that only says what the abstract supports, and for a
10-paper sample a 5-second animated clip to share. Records are 100 recent arXiv abstracts across
cs.CL, cs.LG, cs.CV and stat.ML, fetched with a pinned query (`scripts/fetch_arxiv.py`).

## Architecture

```
arXiv abstracts (JSONL) → planner agent (LLM) → GPU tools (image / audio / video Jobs)
                → judge → object storage (S3) → traces, metrics, SLO + cost report
```

| Path | What lives there |
|---|---|
| `data/` | Input records (`id` + fields). 100 for image/audio, 10 for video |
| `scripts/fetch_arxiv.py` | Pinned arXiv query that produces `data/records.jsonl` |
| `src/capstone/pipeline.py` | The run loop: plan → judge → image → speech → video, resumable |
| `src/capstone/tools/` | Agent tools: `submit_gpu_job`, `get_job_status`, `wait_for_job`, `judge_narration`, `judge_image` |
| `src/capstone/llm.py` | Planner + faithfulness judge (offline mock, or any OpenAI-compatible API) |
| `src/capstone/backends.py` | GPU backends: `MockBackend` (no credits), `NebiusBackend` (to do) |
| `src/capstone/state.py` | SQLite state per (record, step): intent → submitted → done, with job IDs |
| `src/capstone/storage.py` | Local folder or S3-compatible bucket |
| `src/capstone/jobs/` | Nebius Serverless Job workers for each GPU model (to do) |
| `src/capstone/eval/` | Golden set export, human labels vs. judge verdicts |
| `src/capstone/obs/` | Per-step trace spans and the run report (SLO, cost, go/no-go) |
| `reports/` | Run reports |

## Requirements checklist (peer-review rubric)

- [x] Problem description
- [ ] System: records in, media out on Nebius Serverless AI, full batch
- [ ] Agent with ≥ 2 tools orchestrating async GPU jobs (job IDs, persisted state)
- [ ] Image generation → object storage
- [ ] Audio generation → object storage
- [ ] Video generation → object storage
- [ ] Cost report with per-asset breakdown
- [x] Reliability: killed run resumes without redoing finished work (mock; re-prove on Nebius)
- [ ] Observability: per-record trace, metrics, logs, dashboard
- [ ] Reproducibility: pinned versions, prompts, inputs; OpenAI- and S3-compatible
- [ ] Presentation: clear write-up, how to run, results

## Run

No credits needed for the mock run:

```bash
uv sync --extra dev
uv run capstone run --run-id demo --kill-after 60   # simulate a kill mid-batch
uv run capstone run --run-id demo                   # resume: finished steps are skipped
uv run capstone report --run-id demo                # SLO, cost per accepted asset, go/no-go
uv run pytest
```

Eval (golden set):

```bash
uv run capstone eval-export --run-id demo   # writes data/golden.jsonl, fill in each label
uv run capstone eval                        # judge verdicts vs. your labels
```

Real run: `cp .env.example .env`, fill in Nebius and S3 credentials, then add
`--llm openai --backend nebius --storage s3`.

## License

MIT
