"""Per-record traces: one JSON span per step, answering "why this cost" and "why this long"."""

import json
import threading
import time
from contextlib import contextmanager
from pathlib import Path

from capstone.config import RATE_PER_S


class Tracer:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def emit(self, **span):
        span.setdefault("ts", time.time())
        with self._lock, open(self.path, "a") as f:
            f.write(json.dumps(span) + "\n")

    @contextmanager
    def span(self, record_id: str, step: str, **attrs):
        """Yields a dict the caller fills in (status, gpu_seconds, polls, reason...)."""
        data = dict(attrs)
        start = time.time()
        try:
            yield data
        except Exception as e:
            data.setdefault("status", "error")
            data["reason"] = f"{type(e).__name__}: {e}"
            raise
        finally:
            gpu_s = data.get("gpu_seconds", 0.0)
            self.emit(
                record_id=record_id,
                step=step,
                start=start,
                wall_seconds=round(time.time() - start, 4),
                gpu_cost_usd=round(gpu_s * RATE_PER_S, 6),
                **{"status": "ok", **data},
            )

    def load(self) -> list[dict]:
        if not self.path.exists():
            return []
        return [json.loads(line) for line in open(self.path) if line.strip()]
