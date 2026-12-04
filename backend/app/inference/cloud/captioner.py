from __future__ import annotations

import base64
from pathlib import Path

from app.inference.cloud.base import cloud_client


class CloudCaptioner:
    def caption(self, image_path: Path, *, verbosity: str = "detailed") -> str:
        data = base64.b64encode(image_path.read_bytes()).decode("ascii")
        prompt = "Describe this image carefully for a blind listener." + (
            " Be brief." if verbosity == "brief" else ""
        )
        with cloud_client() as client:
            res = client.post(
                "/v1/chat/completions",
                json={
                    "model": "gpt-4o-mini",
                    "messages": [
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": prompt},
                                {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{data}"}},
                            ],
                        }
                    ],
                    "max_tokens": 120,
                },
            )
            res.raise_for_status()
            return res.json()["choices"][0]["message"]["content"].strip()

    def caption_batch(self, image_paths: list[Path], *, verbosity: str = "detailed") -> list[str]:
        return [self.caption(p, verbosity=verbosity) for p in image_paths]
