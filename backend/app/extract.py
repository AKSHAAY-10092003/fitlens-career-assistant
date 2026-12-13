"""Turn an uploaded file into plain text. No LLM involved."""
import io
import re

from docx import Document
from pypdf import PdfReader

from .errors import BadInput

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}


def extract_text(filename: str, data: bytes) -> str:
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in SUPPORTED_EXTENSIONS:
        raise BadInput(f"Unsupported file type '{ext or filename}'. Use PDF, DOCX, TXT or MD.")
    try:
        if ext == ".pdf":
            text = _pdf_text(data)
        elif ext == ".docx":
            text = _docx_text(data)
        else:
            text = data.decode("utf-8", errors="ignore")
    except BadInput:
        raise
    except Exception as exc:  # noqa: BLE001 - corrupt files raise many different errors
        raise BadInput(f"Could not read '{filename}'. Is the file valid?") from exc
    text = clean_text(text)
    if not text:
        raise BadInput(f"No text found in '{filename}'. Scanned/image-only files are not supported.")
    return text


def clean_text(text: str) -> str:
    text = text.replace("\x00", "").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t ]+", " ", text)
    text = re.sub(r"\n\s*\n\s*\n+", "\n\n", text)
    return text.strip()


def _pdf_text(data: bytes) -> str:
    reader = PdfReader(io.BytesIO(data))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def _docx_text(data: bytes) -> str:
    doc = Document(io.BytesIO(data))
    parts = [p.text for p in doc.paragraphs]
    for table in doc.tables:  # many resumes are laid out in tables
        for row in table.rows:
            parts.append(" | ".join(cell.text for cell in row.cells))
    return "\n".join(parts)
