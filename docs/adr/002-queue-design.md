# ADR 002: Inference queue

## Status
Accepted

## Context
Synchronous BLIP/Piper calls blocked HTTP requests and prevented progress streaming.

## Decision
- Redis sorted-set priority queue (`interactive` before `batch`) with in-memory fallback for tests.
- API enqueues jobs; `inference-worker` processes them; sync routes may also run the pipeline inline for demo UX.
- Jobs support timeout, cancel, and progress; WebSocket streams session events with `last_event_id` resume.
- Micro-batching exposed on caption/OCR ports when callers pass multiple images.

## Consequences
Interactive asks are not starved by PDF batch pages. Clients can reconnect without losing events.
