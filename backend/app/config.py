"""App settings, read once from environment variables (and the .env file)."""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
# One .env in the project root serves Docker and local runs (backend/.env still works as a fallback).
# Real environment variables (e.g. docker --env-file) always win over the files.
load_dotenv(BACKEND_DIR.parent / ".env")
load_dotenv(BACKEND_DIR / ".env")


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str
    gemini_model: str
    data_dir: Path
    frontend_dist: Path
    max_upload_bytes: int = 5 * 1024 * 1024  # 5 MB per file
    max_document_chars: int = 30_000  # longer resumes/JDs are almost certainly not one document
    min_document_chars: int = 150  # shorter than this cannot be a real resume or JD
    max_chat_chars: int = 2_000
    chat_memory_turns: int = 3  # how many past Q&A pairs the router and answerer see


def load_settings() -> Settings:
    return Settings(
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip(),
        data_dir=Path(os.getenv("DATA_DIR", BACKEND_DIR / "data")),
        frontend_dist=Path(os.getenv("FRONTEND_DIST", BACKEND_DIR.parent / "frontend" / "dist")),
    )
