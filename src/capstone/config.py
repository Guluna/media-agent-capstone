"""Pinned models, GPU rates, SLO targets and paths for the capstone."""

from dataclasses import dataclass, field

# Nebius gpu-l40s-a, 1gpu-8vcpu-32gb (course Module 1 baseline, measured 2026-11-02)
L40S_USD_PER_HOUR = 1.5484
RATE_PER_S = L40S_USD_PER_HOUR / 3600

MODELS = {
    "image": "Efficient-Large-Model/Sana_1600M_1024px_diffusers",
    "speech": "hexgrad/Kokoro-82M",
    "video": "Wan-AI/Wan2.2-TI2V-5B-Diffusers",
}

# Expected generation seconds per asset (course baselines; speech is an assumption to re-measure)
GEN_SECONDS = {"image": 4.42, "speech": 8.0, "video": 157.49}
# Fixed startup + model load seconds per worker (shard Job)
FIXED_SECONDS = {"image": 0.1140 / RATE_PER_S, "speech": 0.1042 / RATE_PER_S, "video": 722.20}
SHARDS = {"image": 2, "speech": 1, "video": 2}

ASSET_EXT = {"image": "png", "speech": "mp3", "video": "mp4"}

VIDEO_SAMPLE_SIZE = 10
VIDEO_SAMPLE_SEED = 42
MAX_RETRIES = 2


@dataclass(frozen=True)
class SLO:
    success_rate_min: float = 0.95
    p95_seconds_max: float = 120.0  # per image/speech asset
    cost_per_accepted_max: float = 0.03


@dataclass
class Settings:
    run_id: str = "dev"
    state_dir: str = "state"
    output_dir: str = "outputs"
    reports_dir: str = "reports"
    workers: int = 10
    slo: SLO = field(default_factory=SLO)
