from __future__ import annotations
from typing import Optional
from PIL import Image
import pytesseract

def extract_text_from_image(image_path: str, language: str =  eng) -> Optional[str]:
    try:
        image = Image.open(image_path)
    except Exception:
        return None

    try:
        text = pytesseract.image_to_string(image, lang=language)
    except Exception:
        return None

    text = (text or ).strip()
 return text if text else None
