from __future__ import annotations

from prometheus_client import Counter, Gauge, Histogram, generate_latest, CONTENT_TYPE_LATEST

QUEUE_WAIT = Histogram(
    "narrator_queue_wait_seconds",
    "Time jobs spend waiting in the queue",
    buckets=(0.01, 0.05, 0.1, 0.5, 1, 2, 5, 15, 60),
)
INFERENCE_SECONDS = Histogram(
    "narrator_inference_seconds",
    "Inference duration by job type",
    labelnames=("job_type", "model"),
    buckets=(0.1, 0.5, 1, 2, 5, 10, 30, 60, 120),
)
CACHE_HITS = Counter("narrator_model_cache_hits_total", "Model registry cache hits")
CACHE_MISSES = Counter("narrator_model_cache_misses_total", "Model registry cache misses")
ACTIVE_SESSIONS = Gauge("narrator_active_sessions", "Active narration sessions")
jobs_gauge = Gauge("narrator_jobs", "Jobs by status", labelnames=("status",))


def metrics_payload() -> tuple[bytes, str]:
    return generate_latest(), CONTENT_TYPE_LATEST
