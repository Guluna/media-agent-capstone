import json
import random
from pathlib import Path

from capstone.config import VIDEO_SAMPLE_SEED, VIDEO_SAMPLE_SIZE


def load_records(path: str | Path, limit: int | None = None) -> list[dict]:
    with open(path) as f:
        records = [json.loads(line) for line in f if line.strip()]
    for r in records:
        if "id" not in r:
            raise ValueError(f"record without id: {r}")
    return records[:limit] if limit else records


def video_sample(
    records: list[dict], k: int = VIDEO_SAMPLE_SIZE, seed: int = VIDEO_SAMPLE_SEED
) -> set[str]:
    ids = sorted(r["id"] for r in records)
    return set(random.Random(seed).sample(ids, min(k, len(ids))))
