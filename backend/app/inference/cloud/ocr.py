from __future__ import annotations

import base64
from pathlib import Path

from app.inference.cloud.base import cloud_client


class CloudOCR:
    def extract(self, image_path: Path) -> str:
        data = base64.b64encode(image_path.read_bytes()).decode("ascii")
        with cloud_client() as client:
            res = client.post(
                "/v1/chat/completions",
                json={
                    "model": "gpt-4o-mini",
                    "messages": [
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": "Extract all visible text from this image. Return text only."},
                                {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{data}"}},
                            ],
                        }
                    ],
                    "max_tokens": 500,
                },
            )
            res.raise_for_status()
            return res.json()["choices"][0]["message"]["content"].strip()

    def extract_batch(self, image_paths: list[Path]) -> list[str]:
        return [self.extract(p) for p in image_paths]
