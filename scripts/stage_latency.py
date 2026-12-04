#!/usr/bin/env python3
"""Per-stage latency for caption, OCR, VQA, page extract, TTS on fixed fixtures.

Usage:
  python scripts/stage_latency.py            # in-process (needs deps + models)
  python scripts/stage_latency.py --api      # via running API at :8000
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = ROOT / "reports" / "stage_latency.json"
API = "http://localhost:8000"

# Fixed inputs (first clean + first text-rich image, one VQA pair, one fixture page)
IMAGE_CLEAN = DATA / "images" / "I01_person_car.png"
IMAGE_OCR = DATA / "images" / "I05_street_sign.png"
PAGE_FIXTURE = "fixture:simple_article.html"
TTS_TEXT = "The image shows a person in a blue shirt standing beside a red car."
VQA_Q = "What color is the shirt?"


def _ms(t0: float) -> int:
    return int((time.perf_counter() - t0) * 1000)


def run_inprocess() -> dict:
    sys.path.insert(0, str(ROOT / "backend"))
    from app.config import get_settings
    from app.runtime import load_models, get_captioner, get_vqa, get_tts
    from app.services.ocr import extract_text
    from app.services.web_extract import extract_from_file

    settings = get_settings()
    load_models()
    results: dict[str, list[int]] = {
        "caption_ms": [],
        "ocr_ms": [],
        "vqa_ms": [],
        "extract_ms": [],
        "tts_ms": [],
    }
    captioner = get_captioner()
    vqa = get_vqa()
    tts = get_tts()

    for _ in range(2):
        t0 = time.perf_counter()
        captioner.caption(IMAGE_CLEAN)
        results["caption_ms"].append(_ms(t0))

        t0 = time.perf_counter()
        extract_text(IMAGE_OCR)
        results["ocr_ms"].append(_ms(t0))

        t0 = time.perf_counter()
        vqa.ask(IMAGE_CLEAN, VQA_Q)
        results["vqa_ms"].append(_ms(t0))

        t0 = time.perf_counter()
        extract_from_file(DATA / "webpages" / "simple_article.html")
        results["extract_ms"].append(_ms(t0))

        t0 = time.perf_counter()
        tts.synthesize(TTS_TEXT, session_id="latency")
        results["tts_ms"].append(_ms(t0))

    return _summarize(results, mode="inprocess", settings=settings)


def run_api() -> dict:
    import httpx

    results: dict[str, list[int]] = {
        "caption_pipeline_ms": [],  # full image narrate (caption+ocr+tts)
        "vqa_ms": [],
        "extract_pipeline_ms": [],
    }
    with httpx.Client(timeout=600.0) as client:
        health = client.get(f"{API}/api/health")
        health.raise_for_status()
        for path in (IMAGE_CLEAN, IMAGE_OCR):
            t0 = time.perf_counter()
            with path.open("rb") as img:
                res = client.post(
                    f"{API}/api/narrate/image",
                    files={"image": (path.name, img, "image/png")},
                )
            res.raise_for_status()
            body = res.json()
            results["caption_pipeline_ms"].append(body.get("latency_ms") or _ms(t0))
            sid = body["session_id"]

            t0 = time.perf_counter()
            ask = client.post(
                f"{API}/api/narrate/image/ask",
                json={"session_id": sid, "question": VQA_Q},
            )
            ask.raise_for_status()
            results["vqa_ms"].append(_ms(t0))

        t0 = time.perf_counter()
        page = client.post(f"{API}/api/narrate/page", json={"url": PAGE_FIXTURE})
        page.raise_for_status()
        results["extract_pipeline_ms"].append(_ms(t0))

    return _summarize(results, mode="api")


def _summarize(results: dict, mode: str, settings=None) -> dict:
    summary = {"mode": mode, "stages": {}}
    for key, vals in results.items():
        if not vals:
            continue
        summary["stages"][key] = {
            "samples": vals,
            "p50_ms": int(statistics.median(vals)),
            "p95_ms": int(sorted(vals)[max(0, int(len(vals) * 0.95) - 1)]),
            "mean_ms": int(statistics.mean(vals)),
        }
    if settings is not None:
        summary["models"] = {
            "caption": settings.caption_model_id,
            "vqa": settings.vqa_model_id,
            "tts": settings.piper_voice_name,
        }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    csv_path = OUT.with_suffix(".csv")
    rows = []
    for stage, stats in summary["stages"].items():
        rows.append({"stage": stage, **{k: v for k, v in stats.items() if k != "samples"}})
    if rows:
        with csv_path.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
    print(json.dumps(summary, indent=2))
    print("Wrote", OUT)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--api", action="store_true")
    args = parser.parse_args()
    if not IMAGE_CLEAN.exists():
        raise SystemExit(f"Missing fixture {IMAGE_CLEAN}")
    if args.api:
        run_api()
    else:
        run_inprocess()


if __name__ == "__main__":
    main()
