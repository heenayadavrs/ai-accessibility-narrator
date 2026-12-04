# v0 baseline inventory

Tag: `v0-baseline`  
Date: 2026-04-04  
Source: code audit of the local MVP (FastAPI + Next.js + SQLite).

## Models

| Capability | Asset | Runtime | Blocking |
| --- | --- | --- | --- |
| Caption | `Salesforce/blip-image-captioning-base` | In-process CPU (Transformers) | Yes — request thread |
| VQA | `Salesforce/blip-vqa-base` | In-process CPU (Transformers) | Yes — request thread |
| OCR | Tesseract via `pytesseract` | Local process | Yes (optional path) |
| TTS | Piper `en_US-libritts-high` | In-process ONNX | Yes — one WAV per segment |
| Web extract | httpx + BeautifulSoup; Playwright fallback | Network + CPU | Yes — await in route |
| LLM / STT | None in MVP | — | — |

Weights live under Hugging Face cache / `piper_voices`. No third-party AI upload in `RUNTIME_MODE=local`.

## Latency (recorded)

Prior smoke ([docs/EVALUATION.md](EVALUATION.md)): full image narration ~**3600 ms**.

Stage script: `python scripts/stage_latency.py` (in-process) or `--api`.  
Output: `reports/stage_latency.json` (generated when models are warm).

Expected order of magnitude on CPU (from demo runs):

| Stage | Typical |
| --- | --- |
| Caption (BLIP) | 1.5–3 s |
| OCR (Tesseract) | 0.2–0.8 s |
| VQA (BLIP) | 1–2.5 s |
| Page extract (fixture) | &lt;50 ms |
| TTS (Piper, one sentence) | 0.1–0.5 s |

## Module tags

| Module | Path | Decision | Notes |
| --- | --- | --- | --- |
| Sentence split | `backend/app/services/segmentation.py` | **keep** | Segment-level sync |
| HTML extract | `backend/app/services/web_extract.py` | **refactor** | Need pinned-IP SSRF + redirect re-check |
| Caption / VQA / OCR / TTS | `backend/app/services/*` | **refactor** | Behind inference ports |
| Narration stage UI | `frontend/components/*` | **keep** | Audio-first, no chat bubbles |
| Axe smoke | `frontend/tests/a11y.spec.ts` | **keep** | Extend in CI |
| Hedged captions | captioning / vqa | **keep** | Product truth |
| Settings / health / schemas | `config.py`, `api/health.py` | **refactor** | Typed settings + error envelope |
| Session / segment / QA ORM | `db.py` | **refactor** | Migrate to Postgres + Alembic |
| Runtime singletons | `runtime.py` | **rewrite** | Model registry + LRU |
| Sync narrate routes | `api/image.py`, `api/page.py` | **rewrite** | Queue + WebSocket |
| SQLite `create_all` | `db.py` | **rewrite** | Alembic + pgvector |
| Whole-clip WAV only | `tts.py` | **rewrite** | Streaming + timestamps |

## Blocking map (v0)

```
POST /api/narrate/image
  → save upload
  → BLIP caption (block)
  → OCR (block)
  → Piper TTS × N segments (block)
  → SQLite commit
  → JSON response (no progress stream)

POST /api/narrate/image/ask
  → BLIP VQA (block) → TTS (block)

POST /api/narrate/page
  → SSRF check (once) → fetch → parse → TTS × N (block)
```

Outbound: webpage URL fetch only. Image bytes stay on disk under `storage/uploads`.
