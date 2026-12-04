from __future__ import annotations

from pathlib import Path

from PIL import Image

UNCERTAIN_HINTS = ("blurry", "dark", "unclear", "low light", "low-light", "occluded", "hidden", "partial")


class LocalCaptioner:
    def __init__(self, model_id: str):
        self.model_id = model_id
        self._processor = None
        self._model = None
        self._load()

    def _load(self) -> None:
        try:
            from transformers import BlipForConditionalGeneration, BlipProcessor

            self._processor = BlipProcessor.from_pretrained(self.model_id)
            self._model = BlipForConditionalGeneration.from_pretrained(self.model_id)
            self._model.eval()
        except Exception:  # noqa: BLE001
            self._processor = None
            self._model = None

    def caption(self, image_path: Path, *, verbosity: str = "detailed") -> str:
        if self._model is None or self._processor is None:
            return f"A local caption placeholder for {image_path.name}."
        image = Image.open(image_path).convert("RGB")
        inputs = self._processor(images=image, return_tensors="pt")
        max_tokens = 40 if verbosity == "brief" else 60
        out = self._model.generate(**inputs, max_new_tokens=max_tokens)
        text = self._processor.decode(out[0], skip_special_tokens=True).strip()
        return self._hedge(text, verbosity)

    def caption_batch(self, image_paths: list[Path], *, verbosity: str = "detailed") -> list[str]:
        return [self.caption(p, verbosity=verbosity) for p in image_paths]

    def _hedge(self, caption: str, verbosity: str) -> str:
        lower = caption.lower()
        if any(h in lower for h in UNCERTAIN_HINTS):
            if "unclear" not in lower and "difficult" not in lower:
                caption = f"{caption.rstrip('.')}; some details are difficult to determine."
        if caption and not caption.lower().startswith(("a ", "the ", "an ", "this ", "it ")):
            caption = f"The image shows {caption}"
        if verbosity == "brief":
            # Keep first clause
            caption = caption.split(";")[0].split(".")[0] + "."
        if not caption.endswith((".", "!", "?")):
            caption = f"{caption}."
        return caption
