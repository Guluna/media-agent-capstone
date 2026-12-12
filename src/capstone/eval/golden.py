"""Golden set: hand-labelled narrations, compared with the judge's verdicts."""

import json
from pathlib import Path


def export_for_labelling(state_rows: list[dict], out: str | Path, n: int = 20) -> int:
    """Write n planned narrations to a JSONL file with an empty human `label` to fill in."""
    plans = sorted(
        (r for r in state_rows if r["step"] == "plan" and r["output"]), key=lambda r: r["record_id"]
    )
    with open(out, "w") as f:
        for r in plans[:n]:
            f.write(
                json.dumps(
                    {
                        "id": r["record_id"],
                        "narration": r["output"]["plan"]["narration"],
                        "label": "",  # fill in: faithful | unfaithful
                        "notes": "",
                    }
                )
                + "\n"
            )
    return min(n, len(plans))


def compare(golden: list[dict], abstracts: dict[str, str], judge) -> dict:
    """Agreement between human labels and judge(abstract, narration) verdicts.
    'Positive' = unfaithful, since catching unfaithful narrations is the judge's job."""
    tp = fp = tn = fn = 0
    disagreements = []
    for g in golden:
        if g["label"] not in ("faithful", "unfaithful"):
            continue
        pred = judge(abstracts[g["id"]], g["narration"])["verdict"]
        human_bad, judge_bad = g["label"] == "unfaithful", pred == "unfaithful"
        tp += human_bad and judge_bad
        fn += human_bad and not judge_bad
        fp += judge_bad and not human_bad
        tn += not human_bad and not judge_bad
        if human_bad != judge_bad:
            disagreements.append({"id": g["id"], "human": g["label"], "judge": pred})
    n = tp + fp + tn + fn
    return {
        "labelled": n,
        "accuracy": round((tp + tn) / n, 3) if n else None,
        "precision_unfaithful": round(tp / (tp + fp), 3) if tp + fp else None,
        "recall_unfaithful": round(tp / (tp + fn), 3) if tp + fn else None,
        "confusion": {"tp": tp, "fp": fp, "tn": tn, "fn": fn},
        "disagreements": disagreements,
    }
