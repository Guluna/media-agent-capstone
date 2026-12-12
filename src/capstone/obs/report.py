"""Run metrics, cost report and SLO check, from the persisted state and the trace."""

import json
import math
from collections import defaultdict
from pathlib import Path

from capstone.config import FIXED_SECONDS, RATE_PER_S, SHARDS, SLO, VIDEO_SAMPLE_SIZE

GPU_ROLES = ("image", "speech", "video")


def p95(values: list[float]) -> float:
    if not values:
        return 0.0
    v = sorted(values)
    return v[max(0, math.ceil(0.95 * len(v)) - 1)]


def build_report(
    state_rows: list[dict],
    spans: list[dict],
    n_records: int,
    slo: SLO = SLO(),
    llm_cost_usd: float = 0.0,
) -> dict:
    done = [r for r in state_rows if r["step"] in GPU_ROLES and r["status"] == "done"]
    expected = 2 * n_records + min(VIDEO_SAMPLE_SIZE, n_records)
    accepted = len(done)

    marginal = defaultdict(float)
    attempts = defaultdict(int)
    for s in spans:
        if s["step"] in GPU_ROLES and s.get("status") not in ("resumed_skip", "error"):
            marginal[s["step"]] += s.get("gpu_cost_usd", 0.0)
            attempts[s["step"]] += 1
    used_roles = [r for r in GPU_ROLES if attempts[r]]
    fixed = {r: SHARDS[r] * FIXED_SECONDS[r] * RATE_PER_S for r in used_roles}
    total = sum(marginal.values()) + sum(fixed.values()) + llm_cost_usd

    by_role = {}
    for r in GPU_ROLES:
        n_done = sum(1 for d in done if d["step"] == r)
        by_role[r] = {
            "accepted": n_done,
            "attempts": attempts[r],
            "fixed_usd": round(fixed.get(r, 0.0), 4),
            "marginal_usd": round(marginal[r], 4),
            "cost_per_accepted_usd": round((fixed.get(r, 0) + marginal[r]) / n_done, 4)
            if n_done
            else None,
        }

    times = [d["output"]["asset_seconds"] for d in done if d["step"] in ("image", "speech")]
    plan_rows = [r for r in state_rows if r["step"] == "plan"]
    success_rate = accepted / expected if expected else 0.0
    cpa = total / accepted if accepted else float("inf")
    checks = {
        "success_rate": (
            success_rate >= slo.success_rate_min,
            round(success_rate, 4),
            slo.success_rate_min,
        ),
        "p95_seconds": (
            p95(times) <= slo.p95_seconds_max,
            round(p95(times), 2),
            slo.p95_seconds_max,
        ),
        "cost_per_accepted_usd": (
            cpa <= slo.cost_per_accepted_max,
            round(cpa, 4),
            slo.cost_per_accepted_max,
        ),
    }
    per_record = defaultdict(lambda: {"gpu_cost_usd": 0.0, "asset_seconds": 0.0, "attempts": 0})
    for s in spans:
        if s["step"] in GPU_ROLES and s.get("status") != "resumed_skip":
            pr = per_record[s["record_id"]]
            pr["gpu_cost_usd"] += s.get("gpu_cost_usd", 0.0)
            pr["asset_seconds"] += s.get("asset_seconds", 0.0)
            pr["attempts"] += 1
    costliest = sorted(per_record.items(), key=lambda kv: -kv[1]["gpu_cost_usd"])[:5]
    return {
        "records": n_records,
        "plans_accepted": sum(1 for r in plan_rows if r["status"] == "done"),
        "plans_rejected": sum(1 for r in plan_rows if r["status"] == "failed"),
        "assets_expected": expected,
        "assets_accepted": accepted,
        "resumed_skips": sum(1 for s in spans if s.get("status") == "resumed_skip"),
        "resumed_jobs": sum(1 for s in spans if s.get("resumed_job")),
        "cost": {
            "total_usd": round(total, 4),
            "llm_usd": round(llm_cost_usd, 4),
            "cost_per_accepted_usd": round(cpa, 4),
            "by_role": by_role,
        },
        "slo": {k: {"pass": v[0], "value": v[1], "target": v[2]} for k, v in checks.items()},
        "go": all(v[0] for v in checks.values()),
        "costliest_records": [
            {"record_id": k, **{kk: round(vv, 4) for kk, vv in v.items()}} for k, v in costliest
        ],
    }


def to_markdown(run_id: str, rep: dict) -> str:
    c = rep["cost"]
    lines = [
        f"# Run report: `{run_id}`",
        "",
        f"**Go / no-go: {'GO' if rep['go'] else 'NO-GO'}**",
        "",
        "## SLO",
        "",
        "| Metric | Value | Target | Pass |",
        "|---|---|---|---|",
    ]
    for k, v in rep["slo"].items():
        cmp = "≥" if k == "success_rate" else "≤"
        lines.append(
            f"| {k} | {v['value']} | {cmp} {v['target']} | {'✅' if v['pass'] else '❌'} |"
        )
    lines += [
        "",
        "## Throughput",
        "",
        f"- Records: {rep['records']} (plans accepted {rep['plans_accepted']}, rejected {rep['plans_rejected']})",
        f"- Assets accepted: {rep['assets_accepted']} / {rep['assets_expected']}",
        f"- Resume: {rep['resumed_skips']} finished steps skipped, {rep['resumed_jobs']} in-flight jobs recovered",
        "",
        "## Cost",
        "",
        (
            f"Total **${c['total_usd']}**, cost per accepted asset "
            f"**${c['cost_per_accepted_usd']}** (LLM ${c['llm_usd']})."
        ),
        "",
        "| Role | Accepted | GPU attempts | Fixed $ | Marginal $ | $ / accepted |",
        "|---|---|---|---|---|---|",
    ]
    for r, v in c["by_role"].items():
        lines.append(
            f"| {r} | {v['accepted']} | {v['attempts']} | {v['fixed_usd']} | {v['marginal_usd']} | "
            f"{v['cost_per_accepted_usd']} |"
        )
    lines += [
        "",
        "## Costliest records",
        "",
        "| Record | GPU $ | Asset seconds | Attempts |",
        "|---|---|---|---|",
    ]
    for r in rep["costliest_records"]:
        lines.append(
            f"| {r['record_id']} | {r['gpu_cost_usd']} | {r['asset_seconds']} | {r['attempts']} |"
        )
    return "\n".join(lines) + "\n"


def write_report(run_id: str, rep: dict, reports_dir: str | Path) -> Path:
    d = Path(reports_dir)
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{run_id}.json").write_text(json.dumps(rep, indent=2))
    path = d / f"{run_id}.md"
    path.write_text(to_markdown(run_id, rep))
    return path
