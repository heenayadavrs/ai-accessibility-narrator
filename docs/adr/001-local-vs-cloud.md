# ADR 001: Local vs cloud inference

## Status
Accepted

## Context
The product is privacy-first. Users need an offline path that never uploads image bytes.

## Decision
- Default `runtime_mode=local` and per-session `inference_mode=local`.
- Six ports (`Captioner`, `OCREngine`, `DocumentParser`, `STT`, `TTS`, `LLM`) each have local and cloud adapters.
- Cloud is opt-in per session via UI toggle / API field.
- A CI test asserts local adapters make no outbound sockets/HTTP.

## Consequences
Local demos work offline. Cloud quality can improve when users explicitly enable it.
