from __future__ import annotations

from pathlib import Path


class LocalOCR:
    def extract(self, image_path: Path) -> str:
        try:
            import pytesseract
            from PIL import Image

            image = Image.open(image_path).convert("RGB")
            text = pytesseract.image_to_string(image) or ""
            return " ".join(text.split())
        except Exception:  # noqa: BLE001
            return ""

    def extract_batch(self, image_paths: list[Path]) -> list[str]:
        return [self.extract(p) for p in image_paths]
