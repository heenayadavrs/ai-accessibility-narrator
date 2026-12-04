# Technical Requirements Document (TRD)

## Stack
- Frontend: Next.js App Router + TypeScript PWA (`:3000`)
- API: FastAPI + Python 3.11 (`:8000`)
- Worker: `python -m app.worker`
- Queue: Redis (memory fallback in tests)
- DB: Postgres + pgvector (SQLite for local/unit tests)
- Objects: MinIO
- Models: BLIP caption/VQA, Tesseract, Piper TTS; cloud adapters optional
- Observability: Prometheus `/metrics`, OpenTelemetry (optional), Grafana dashboard JSON

## API (selected)
- `GET /api/health`, `GET /api/ready`, `GET /metrics`
- `POST /api/narrate/image`, `POST /api/narrate/image/ask`
- `POST /api/narrate/page`, `POST /api/narrate/pdf`, `POST /api/narrate/screen`
- `GET /api/sessions/{id}`, `WS /ws/sessions/{id}`
- `GET|POST /api/jobs/{id}`, `POST /api/jobs/{id}/cancel`
- `PUT /api/preferences`, `DELETE /api/privacy/me`

## Sync
Segment-level WAV clips with optional word timestamps for highlighting. Streaming TTS chunks available via `TTS.synthesize_stream`.

## Privacy
Local default. No third-party AI image upload unless session opts into cloud. Encrypted-at-rest helpers + retention cleanup + delete-my-data.
