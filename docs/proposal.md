# Capstone Proposal: Research Paper Explainers

Standard track · DataTalks.Club *Production AI Agents for Generative Media* · Attempt 1 due 15 Jan 2027

## 1. Problem and User

- **Who is the user or audience?** Graduate students, researchers and data science practitioners who
  can't keep up with the stream of new arXiv papers in their field, plus lab and newsletter editors
  who share "papers of the week".
- **What personalized media asset set does each run produce, and why does it matter?** For each paper:
  a **cover illustration** that captures the core idea visually, a **45-second spoken summary**
  (problem, method, key result) to listen to on the go, and for a 10-paper sample a **5-second
  animated clip** for social posts. It turns a dense abstract into something you can skim, hear or share
  in under a minute, and the narration only says what the abstract supports.

## 2. Input Records (`JSONL`)

- **Dataset source:** the public arXiv API (metadata is released under CC0). Pulled with a pinned,
  reproducible query by `scripts/fetch_arxiv.py` into `data/records.jsonl`.
- **Schema:** `id` (arXiv id), `title`, `abstract`, `primary_category`, `authors`, `published`, `url`.
- **Selection:** the first 25 papers submitted in November 2026 with primary category `cs.CL`,
  `cs.LG`, `cs.CV` or `stat.ML` (100 total, all from 1–3 Nov 2026).
- **Target batch size:** 100 records for image + speech, and a deterministic 10-record sample
  (`seed=42`) escalated to video.

## 3. GPU Media Models

| Role | Exact Model ID & Revision | Modality | Target GPU & Preset | Licence Link |
|---|---|---|---|---|
| `image` | `Efficient-Large-Model/Sana_1600M_1024px_diffusers` (`ac0da2ff...`) | Text-to-image (`1024x1024` PNG) | `gpu-l40s-a` (`1gpu-8vcpu-32gb`) | [Apache-2.0](https://huggingface.co/Efficient-Large-Model/Sana_1600M_1024px_diffusers/blob/main/LICENSE) |
| `speech` | `hexgrad/Kokoro-82M` (`f3ff3571...`) | Text-to-speech (`MP3`, ~45 s) | `gpu-l40s-a` (`1gpu-8vcpu-32gb`) | [Apache-2.0](https://huggingface.co/hexgrad/Kokoro-82M) |
| `video` | `Wan-AI/Wan2.2-TI2V-5B-Diffusers` (`b8fff731...`) | Image+text-to-video (`832x480` MP4, 5 s) | `gpu-l40s-a` (`1gpu-8vcpu-32gb`) | [Apache-2.0](https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B-Diffusers) |

The planner and judge are LLM calls on Nebius Token Factory through the OpenAI-compatible API (model
pinned in config). Full revision hashes get pinned in code once the workers are deployed.

## 4. Pipeline & Quality Checks

**Abstract → Planner (LLM) → GPU tools → Judge → Object storage (S3)**

1. **Plan (`llm`):** reads the abstract and returns structured JSON: `claims` (3–5 short factual
   claims taken from the abstract), `narration` (~110 words built only from those claims),
   `image_prompt` (a visual metaphor for the method, no text) and `motion_prompt`.
2. **Narration judge (`llm`):** checks every sentence of `narration` against the abstract. Any
   unsupported claim triggers a re-plan (max 2 retries).
3. **Cover (`image` tool, shard Job):** renders the illustration, then the image judge checks it.
   Failed covers retry up to 2 times.
4. **Narration (`speech` tool, shard Job):** synthesizes the MP3 once the script passes.
5. **Animation (`video` tool, async Job):** runs as a ticketed GPU Job for the 10 sampled papers whose
   cover passed. The agent submits it, stores the job ID and polls without blocking.
6. **State and resume:** every (record, step) gets a status and job ID in `state/<run_id>.db`. On
   restart the agent skips `done` steps and re-polls `submitted` job IDs instead of resubmitting.

**Two acceptance criteria the judge enforces:**
1. **Faithfulness:** every sentence in the narration is supported by the abstract (no invented numbers,
   datasets or claims). Golden set: 20 narrations labelled faithful/unfaithful by hand, compared with
   the judge's verdicts.
2. **Clean cover:** the illustration has no readable text, fake charts, logos or watermarks, and it
   depicts the `image_prompt` subject.

**Agent tools (≥ 2):** `submit_image_job`, `submit_speech_job`, `submit_video_job`, `get_job_status`,
`judge_asset`.

**SLO (per run, starting targets):** success rate ≥ 95%, p95 time per asset ≤ 120 s for image +
speech, cost per accepted asset ≤ $0.03. Revisit after the first 10-record run.

## 5. Initial Budget Estimate (`gpu-l40s-a` at `$1.5484/h`, `rate = $0.0004301/s`)

Uses the course's Module 1 L40S baseline measurements. The speech time is an assumption, scaled up
from the course's short greeting (1.88 s) to a 45-second narration, and will be re-measured.

| Step | Fixed `F` | Marginal `c × n` | Subtotal |
|---|---|---|---|
| 100 covers + 20% retries = 120 generations, 2 shard Jobs | 2 × $0.1140 = $0.2280 | 120 × ($0.0004301 × 4.42 s) = $0.2281 | $0.456 |
| 100 narrations, 1 shard Job (assume ~8 s each) | 1 × $0.1042 | 100 × ($0.0004301 × 8 s) = $0.3441 | $0.448 |
| 10 videos, 2 shard Jobs | 2 × ($0.0004301 × 722.20 s) = $0.6212 | 10 × ($0.0004301 × 157.49 s) = $0.6774 | $1.299 |
| Planner + judges (LLM, ~400 calls) | — | estimate | ~$0.30 |
| **Total** | | | **~$2.50** |

That is well within a $5 capstone budget, leaving room for a second full run as the resume proof
(kill mid-batch, restart, show that no finished step is redone).

## Next steps

1. Fetch the records with `scripts/fetch_arxiv.py` (done: `data/records.jsonl`).
2. Run one record end to end on Nebius once credits arrive.
3. Run 10 records, measure real times, update the budget and SLO.
4. Full batch, eval against the golden set, cost report, resume demo.
