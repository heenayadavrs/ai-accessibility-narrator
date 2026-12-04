from __future__ import annotations

import json
import threading
import time
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any, Callable

from app.config import get_settings
from app.logging_setup import get_logger

log = get_logger("queue")

PRIORITY_SCORE = {"interactive": 0, "batch": 1}


@dataclass
class Job:
    id: str
    session_id: str
    job_type: str
    priority: str = "interactive"
    payload: dict[str, Any] = field(default_factory=dict)
    timeout_s: float = 120.0
    status: str = "queued"
    progress: float = 0.0
    result: dict[str, Any] | None = None
    error: str | None = None
    created_at: float = field(default_factory=time.time)
    cancel_requested: bool = False


class JobQueue:
    """Redis-backed priority queue with in-memory fallback for tests."""

    def __init__(self):
        self._redis = None
        self._memory: list[Job] = []
        self._jobs: dict[str, Job] = {}
        self._lock = threading.Lock()
        self._cancel: set[str] = set()
        settings = get_settings()
        try:
            import redis

            client = redis.from_url(settings.redis_url, decode_responses=True)
            client.ping()
            self._redis = client
            log.info("queue_backend", backend="redis")
        except Exception:  # noqa: BLE001
            log.info("queue_backend", backend="memory")

    def enqueue(
        self,
        *,
        session_id: str,
        job_type: str,
        payload: dict[str, Any] | None = None,
        priority: str = "interactive",
        timeout_s: float | None = None,
    ) -> Job:
        settings = get_settings()
        job = Job(
            id=str(uuid.uuid4()),
            session_id=session_id,
            job_type=job_type,
            priority=priority if priority in PRIORITY_SCORE else "batch",
            payload=payload or {},
            timeout_s=timeout_s or settings.job_timeout_s,
        )
        with self._lock:
            self._jobs[job.id] = job
            if self._redis is None:
                self._memory.append(job)
                self._memory.sort(key=lambda j: (PRIORITY_SCORE.get(j.priority, 9), j.created_at))
            else:
                score = PRIORITY_SCORE.get(job.priority, 9) * 1e12 + job.created_at
                self._redis.zadd("narrator:jobs", {job.id: score})
                self._redis.set(f"narrator:job:{job.id}", json.dumps(asdict(job)))
        log.info("job_enqueued", job_id=job.id, job_type=job_type, priority=priority)
        return job

    def dequeue(self, block_s: float = 1.0) -> Job | None:
        deadline = time.time() + block_s
        while time.time() < deadline:
            with self._lock:
                if self._redis is None:
                    if self._memory:
                        job = self._memory.pop(0)
                        job.status = "running"
                        return job
                else:
                    items = self._redis.zrange("narrator:jobs", 0, 0)
                    if items:
                        job_id = items[0]
                        self._redis.zrem("narrator:jobs", job_id)
                        raw = self._redis.get(f"narrator:job:{job_id}")
                        if raw:
                            data = json.loads(raw)
                            job = Job(**data)
                            job.status = "running"
                            self._jobs[job.id] = job
                            self._redis.set(f"narrator:job:{job.id}", json.dumps(asdict(job)))
                            return job
            time.sleep(0.05)
        return None

    def get(self, job_id: str) -> Job | None:
        with self._lock:
            if job_id in self._jobs:
                return self._jobs[job_id]
        if self._redis is not None:
            raw = self._redis.get(f"narrator:job:{job_id}")
            if raw:
                return Job(**json.loads(raw))
        return None

    def update(self, job: Job) -> None:
        with self._lock:
            self._jobs[job.id] = job
            if self._redis is not None:
                self._redis.set(f"narrator:job:{job.id}", json.dumps(asdict(job)))

    def cancel(self, job_id: str) -> bool:
        job = self.get(job_id)
        if job is None:
            return False
        job.cancel_requested = True
        if job.status in {"queued", "running"}:
            job.status = "cancelled"
        self._cancel.add(job_id)
        self.update(job)
        return True

    def is_cancelled(self, job_id: str) -> bool:
        if job_id in self._cancel:
            return True
        job = self.get(job_id)
        return bool(job and job.cancel_requested)


_queue: JobQueue | None = None


def get_queue() -> JobQueue:
    global _queue
    if _queue is None:
        _queue = JobQueue()
    return _queue
