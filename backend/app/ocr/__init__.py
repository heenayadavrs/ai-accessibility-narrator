# OCR package facade
from app.inference.registry import resolve


def extract_text(image_path, mode: str = "local") -> str:
    return resolve("ocr", mode).extract(image_path)
