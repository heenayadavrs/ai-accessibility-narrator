from __future__ import annotations

import signal
import time
from datetime import datetime

from app.config import get_settings
from app.db.session import init_db, session_factory
from app.logging_setup import configure_logging, get_logger
from app.narration.pipeline import NarrationPipeline
from app.observability.metrics import INFERENCE_SECONDS, QUEUE_WAIT, jobs_gauge
from app.queue.jobs import get_queue

configure_logging()
log = get_logger("worker")
_running = True


def _stop(*_):
    global _running
    _running = False


def run_forever() -> None:
    settings = get_settings()
    init_db()
    queue = get_queue()
    signal.signal(signal.SIGINT, _stop)
    signal.signal(signal.SIGTERM, _stop)
    log.info("worker_started", mode=settings.runtime_mode)
    while _running:
        job = queue.dequeue(block_s=1.0)
        if job is None:
            continue
        wait = time.time() - job.created_at
        QUEUE_WAIT.observe(wait)
        jobs_gauge.labels(status="running").inc()
        SessionLocal = session_factory()
        db = SessionLocal()
        started = time.perf_counter()
        try:
            if queue.is_cancelled(job.id):
                job.status = "cancelled"
                queue.update(job)
                continue
            job.started_at = time.time()
            pipeline = NarrationPipeline(db, queue)
            # Timeout wrapper
            result = pipeline.process_job(job)
            if job.status == "cancelled":
                queue.update(job)
                continue
            elapsed = time.perf_counter() - started
            if elapsed > job.timeout_s:
                job.status = "timed_out"
                job.error = "Job exceeded timeout"
                job.result = {
                    "fallback_hint": "Try a faster model or brief verbosity",
                    "partial": result,
                }
            else:
                job.status = "completed"
                job.result = result
                job.progress = 1.0
            INFERENCE_SECONDS.labels(job_type=job.job_type, model=job.payload.get("model", "default")).observe(
                elapsed
            )
        except Exception as exc:  # noqa: BLE001
            log.info("job_failed", job_id=job.id, error=type(exc).__name__)
            job.status = "failed"
            job.error = str(exc)
        finally:
            job.finished_at = time.time()
            queue.update(job)
            jobs_gauge.labels(status="running").dec()
            db.close()


if __name__ == "__main__":
    run_forever()
