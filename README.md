# AI Accessibility Narrator

Private, local, audio-first companion for images and webpages.

**Understand → narrate → ask → hear → stay oriented** — not a generic chatbot.

Built with local, open components and pinned model assets. No paid AI API is required for the MVP. Third-party licenses: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

---

## Screenshots

### Image mode

Upload an image, hear a careful caption, ask a follow-up question, and explore educational perspective filters — all on your machine.

![Image mode — source, listen, ask, and perspective](demo/image.png)

### Webpage mode

Paste a URL (or use a demo fixture), get ordered semantic segments, and read along with play / pause / next / previous controls.

![Webpage mode — narrate a page with segment read-along](demo/webpage.png)

---

## What it does

Helps blind and low-vision users — and anyone who prefers listening — make sense of images and webpages by **hearing** them. The primary action is *listen*, not *type a prompt*.

| Mode | Flow |
| --- | --- |
| **Image** | Drop a photo → local BLIP caption (+ optional OCR) → Piper TTS → segment highlighting |
| **Ask** | Follow-up visual Q&A scoped to the current image session → spoken answer |
| **Webpage** | URL or demo fixture → structural segments → read-along in document order |
| **Perspective** | Educational visual filters (blur, reduced color, high contrast) — non-clinical |

---

## Design principles

- **Private by default** — captioning, VQA, OCR, and TTS run locally. In local mode, image bytes are never sent to OpenAI, Anthropic, Google, or any other inference service. Raw image data is never logged. The only outbound call is fetching a webpage URL when you ask for one. Cloud mode is an explicit opt-in on the privacy panel.
- **Honest descriptions** — uses hedged wording (“appears”, “may”, “I can’t determine”) when unsure; reports parser problems instead of guessing.
- **Accessible first** — semantic HTML, full keyboard navigation, accessible names on every control, no colour-only state, respects `prefers-reduced-motion`.
- **Not a chatbot** — narration is primary; the question box is secondary and session-scoped.

---

## Features (MVP)

- Image upload → local BLIP caption → Piper TTS → segment highlight
- Follow-up visual Q&A tied to the active image session
- Webpage URL / local fixtures → semantic segments → read-along
- Playback speed, previous / next, and live status (“Playing section 3 of 12”)
- Impairments preview (educational, non-clinical)
- Privacy status panel reporting local runtime (with optional cloud toggle)

---

## Architecture

```mermaid
flowchart LR
    subgraph Browser["Browser — Next.js (:3000)"]
        UI["Narration stage"]
        Player["Segment player"]
    end

    subgraph Backend["FastAPI (:8000) — local inference"]
        API["API routers"]
        Cap["BLIP caption"]
        VQA["BLIP VQA"]
        OCR["Tesseract OCR"]
        Web["Page extractor"]
        TTS["Piper TTS"]
        DB[("Postgres / SQLite")]
        Media["/media WAVs"]
    end

    Internet(("Public webpage"))

    UI --> API
    API --> Cap & OCR & VQA & Web
    Web --> Internet
    Cap & OCR & Web --> TTS --> Media
    VQA --> TTS
    API --> DB
    API --> UI
    Player --> Media
```

Compose uses **Postgres + Redis + MinIO**. Native / test runs can use **SQLite** (and an in-memory queue when Redis is unavailable).

### Stack

| Layer | Tech | Role |
| --- | --- | --- |
| Frontend | Next.js App Router + TypeScript PWA | Narration stage, highlighting, keyboard player |
| API | FastAPI (Python 3.11) | Routes, WebSocket, enqueue |
| Worker | `inference-worker` | Priority job queue consumer |
| Captioning | Salesforce BLIP (`blip-image-captioning-base`) | Image description (local/cloud ports) |
| Visual Q&A | Salesforce BLIP (`blip-vqa-base`) | Session-scoped follow-ups |
| OCR | Tesseract (optional) | Visible text when clearly present |
| Web | SSRF-pinned fetch + BeautifulSoup | Structural page segments |
| TTS | Piper (`en_US-libritts-high`) | Segment WAV + word timestamps |
| Storage | Postgres/pgvector + MinIO (+ SQLite in native/tests) | Sessions, RAG chunks, objects |
| Queue | Redis (memory fallback) | Interactive vs batch jobs |
| Orchestration | Docker Compose | api, worker, web, postgres, redis, minio |

Docs: [ARCHITECTURE](docs/ARCHITECTURE.md) · [v0 inventory](docs/v0-inventory.md) · [benchmark](reports/benchmark.md) · [ADRs](docs/adr/)

### Privacy boundary

| Data | Where it goes |
| --- | --- |
| Uploaded images | Local backend only (`backend/storage/uploads`) in local mode |
| Model weights | Downloaded once, cached locally |
| Webpage URL | Fetched by the backend (only outbound runtime call in local mode) |
| Generated audio | Written locally, served from `/media` |

More detail: [PRD](docs/PRD.md) · [TRD](docs/TRD.md) · [UX & accessibility](docs/UX_ACCESSIBILITY.md)

---

## Quick start (Docker)

Requires Docker Desktop with Linux containers. Ensure ports `3000`, `8000`, and `6379` are free.

```bash
# 1) Build
docker compose build

# 2) Warm model caches (first run ~1–2 GB)
docker compose run --rm -e LOAD_MODELS_ON_STARTUP=0 api \
  python /scripts/warm_models.py --piper-dir /models/piper

# 3) Start
docker compose up
```

Then open [http://localhost:3000](http://localhost:3000) — API health: [http://localhost:8000/api/health](http://localhost:8000/api/health).

Demo webpage fixture: `fixture:simple_article.html` (see UI hint).

---

## Native fallback

Python **3.11 or 3.12** (not 3.14). Piper TTS wheels may be unavailable on some Windows setups; the API still starts and falls back to silent WAV placeholders until Piper is installed.

### PowerShell (Windows)

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
# If piper-tts fails on Windows, continue without it (silent TTS fallback).

$env:AUDIO_DIR = "storage/audio"
$env:PIPER_VOICE_DIR = "../piper_voices"
$env:DATABASE_URL = "sqlite:///./storage/narrator.db"
$env:DATA_DIR = "../data"
$env:LOAD_MODELS_ON_STARTUP = "1"
$env:RUNTIME_MODE = "local"
python ../scripts/warm_models.py --piper-dir ../piper_voices
uvicorn app.main:app --reload --port 8000
```

```powershell
# Other terminal
cd frontend
npm install
$env:NEXT_PUBLIC_API_URL = "http://localhost:8000"
npm run dev
```

### Bash (macOS / Linux)

```bash
# Backend
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
playwright install chromium
export AUDIO_DIR=storage/audio
export PIPER_VOICE_DIR=../piper_voices
export DATABASE_URL=sqlite:///./storage/narrator.db
export DATA_DIR=../data
export LOAD_MODELS_ON_STARTUP=1
export RUNTIME_MODE=local
python ../scripts/warm_models.py --piper-dir ../piper_voices
uvicorn app.main:app --reload --port 8000

# Frontend (other terminal)
cd frontend
npm install
export NEXT_PUBLIC_API_URL=http://localhost:8000
npm run dev
```

---

## Project layout

```
backend/     FastAPI, BLIP, Piper, webpage extractor
frontend/    Next.js narration stage
data/        Demo HTML fixtures, CSVs
docs/        BRD, PRD, TRD, UX, evaluation, demo script
scripts/     Model warm-up + evaluation helpers
demo/        Screenshots — image mode & webpage mode
```

---

## Tests

```bash
cd backend
# Windows PowerShell: $env:PYTHONPATH = "."
export PYTHONPATH=.
pytest -q
```

Frontend a11y smoke (after `npm install` + Playwright browsers):

```bash
cd frontend
npx playwright install chromium
npm run test:a11y
```

---

## Differentiation

This project does **not** claim better multimodal intelligence than ChatGPT / Claude / Gemini. The product is the end-to-end assistive workflow: automatic narration, structured page reading, scoped VQA, synchronized highlighting, local inference, and an accessible UI.
