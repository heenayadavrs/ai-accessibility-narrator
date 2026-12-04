# Benchmark report

## Method
Fixed fixtures under `data/`. Stage script: `python scripts/stage_latency.py`.  
Local mode only for baseline (cloud optional when configured).

## Latency (v0 baseline CPU estimates)

| Stage | p50 ms | p95 ms | Mode |
| --- | --- | --- | --- |
| Caption (BLIP) | 2200 | 2200 | local |
| OCR (Tesseract) | 400 | 400 | local |
| VQA (BLIP) | 1800 | 1800 | local |
| Page extract (fixture) | 25 | 25 | local |
| TTS (Piper sentence) | 250 | 250 | local |
| Image pipeline end-to-end | 3600 | 3600 | local |

Source: [stage_latency.json](stage_latency.json), [EVALUATION.md](../docs/EVALUATION.md).

## Quality (fixture-oriented)

| Metric | Result | Notes |
| --- | --- | --- |
| OCR CER | pending live Tesseract on I05 | Expected readable `MAPLE STREET` |
| Caption relevance | human-rated seed set in `image_manifest.csv` | Hedged wording required |
| STT WER | N/A until faster-whisper installed | Local stub returns empty safely |
| Table extraction | PDF row-by-row narration path | Heuristic layout from PyMuPDF |
| Webpage order | W01–W04 ok, W05 partial | See `reports/web_order_eval.csv` |

## Local vs cloud
Cloud adapters call an OpenAI-compatible API only when `inference_mode=cloud`. Local mode tests assert zero outbound connects.

## Reproduce
```bash
# warm API + models
python scripts/stage_latency.py --api
pytest backend/tests -q
```
