# Product Requirements Document (PRD)

## Personas
- **Priya** — needs concise image narration and follow-up Q&A
- Same user — needs navigable audio reading of dense articles
- **Vikram** — sighted reviewer using impairment preview for empathy/demo

## Core flows
1. Image: drop → caption → TTS segments → synced highlight → ask → VQA → speak answer
2. Webpage: URL → parse → ordered typed segments → audio → highlight
3. PDF: page-by-page layout → selective OCR → table/chart narration with progress
4. Screen: change-detected frames → latest-only queue → brief/detailed describe-now
5. Impairment preview: blur / reduced color / high contrast (non-clinical)

## Functional requirements
FR1–FR10 from the MVP, plus queued inference, local/cloud adapters, SSRF-hardened fetch, session RAG with citations, streaming TTS timestamps, voice commands, privacy deletion, PWA shell, and resilience scenarios.

## Non-functional
Local-first privacy (offline local mode), semantic accessibility, measured latency, error envelope `{code,message,detail}`, transparent runtime status, observability (metrics/traces).
