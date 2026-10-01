import re
from pathlib import Path

import pdfplumber
import pytesseract
from docx import Document
from PIL import Image


def extract_text(file_path: Path, filename: str) -> str:
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else "txt"

    if ext == "pdf":
        text = _extract_pdf(file_path)
    elif ext == "docx":
        text = _extract_docx(file_path)
    elif ext in {"png", "jpg", "jpeg", "webp", "tif", "tiff", "bmp"}:
        text = _extract_image(file_path)
    else:  # assume plain text
        text = file_path.read_text(encoding="utf-8", errors="ignore")

    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _extract_pdf(path: Path) -> str:
    try:
        with pdfplumber.open(path) as pdf:
            parts = [(page.extract_text() or "") for page in pdf.pages]
        text = "\n".join(parts).strip()
        if len(text) > 50:
            return text
    except Exception:
        pass
    return _ocr_pdf(path)


def _ocr_pdf(path: Path) -> str:
    try:
        from pdf2image import convert_from_path
    except ImportError:
        return ""
    images = convert_from_path(path, dpi=200)
    return "\n".join(pytesseract.image_to_string(img) for img in images)


def _extract_docx(path: Path) -> str:
    doc = Document(str(path))
    parts = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            parts.append(" | ".join(cell.text for cell in row.cells))
    return "\n".join(parts)


def _extract_image(path: Path) -> str:
    return pytesseract.image_to_string(Image.open(path))
