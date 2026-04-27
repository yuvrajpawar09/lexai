import io
import os
from typing import Tuple


def parse_pdf(file_bytes: bytes) -> Tuple[str, int]:
    try:
        import PyPDF2
        reader = PyPDF2.PdfReader(io.BytesIO(file_bytes))
        pages = len(reader.pages)
        text = "\n\n".join(
            page.extract_text() or "" for page in reader.pages
        ).strip()
        return text, pages
    except Exception as e:
        raise ValueError(f"Failed to parse PDF: {e}")


def parse_docx(file_bytes: bytes) -> Tuple[str, int]:
    try:
        from docx import Document
        doc = Document(io.BytesIO(file_bytes))
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        text = "\n\n".join(paragraphs)
        pages = max(1, len(text) // 3000)
        return text, pages
    except Exception as e:
        raise ValueError(f"Failed to parse DOCX: {e}")


def parse_image(file_bytes: bytes) -> Tuple[str, int]:
    try:
        import pytesseract
        from PIL import Image
        img = Image.open(io.BytesIO(file_bytes))
        text = pytesseract.image_to_string(img)
        return text.strip(), 1
    except ImportError:
        raise ValueError("Tesseract OCR not installed. Please install tesseract-ocr and pytesseract.")
    except Exception as e:
        raise ValueError(f"Failed to parse image: {e}")


def parse_txt(file_bytes: bytes) -> Tuple[str, int]:
    text = file_bytes.decode("utf-8", errors="ignore")
    pages = max(1, len(text) // 3000)
    return text, pages


def parse_document(filename: str, file_bytes: bytes) -> Tuple[str, int, str]:
    ext = os.path.splitext(filename.lower())[1]
    if ext == ".pdf":
        text, pages = parse_pdf(file_bytes)
        return text, pages, "pdf"
    elif ext in (".docx", ".doc"):
        text, pages = parse_docx(file_bytes)
        return text, pages, "docx"
    elif ext in (".png", ".jpg", ".jpeg", ".tiff", ".bmp"):
        text, pages = parse_image(file_bytes)
        return text, pages, "image"
    elif ext == ".txt":
        text, pages = parse_txt(file_bytes)
        return text, pages, "txt"
    else:
        raise ValueError(f"Unsupported file type: {ext}. Supported: PDF, DOCX, TXT, PNG, JPG")
