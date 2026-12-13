"""File-based storage. Everything lives under data/ as JSON (truth) + Markdown (view).

data/
  resume.json, resume.md, raw/resume.txt
  index.md
  jobs/job_001.json, jobs/job_001.md, raw/job_001.txt
  chats/<id>.json, chats/<id>.md
  logs/llm_calls.jsonl
"""
import json
import re
import threading
from pathlib import Path

from .errors import NotFound

_JOB_ID = re.compile(r"^job_\d{3,}$")
_CHAT_ID = re.compile(r"^[a-f0-9]{12}$")


class Store:
    def __init__(self, root: Path):
        self.root = root
        self.jobs_dir = root / "jobs"
        self.raw_dir = root / "raw"
        self.chats_dir = root / "chats"
        self.logs_dir = root / "logs"
        for d in (self.jobs_dir, self.raw_dir, self.chats_dir, self.logs_dir):
            d.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()  # single-process app: one lock keeps file writes consistent

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _write(path: Path, content: str) -> None:
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(content, encoding="utf-8")
        tmp.replace(path)  # atomic on the same filesystem

    def _write_json(self, path: Path, data: dict) -> None:
        self._write(path, json.dumps(data, indent=2, ensure_ascii=False))

    @staticmethod
    def _read_json(path: Path) -> dict | None:
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    @staticmethod
    def _check_job_id(job_id: str) -> None:
        if not _JOB_ID.match(job_id):
            raise NotFound(f"Job '{job_id}' not found.")

    # ------------------------------------------------------------------ resume
    def save_resume(self, record: dict, raw_text: str, md: str) -> None:
        with self.lock:
            self._write(self.raw_dir / "resume.txt", raw_text)
            self._write_json(self.root / "resume.json", record)
            self._write(self.root / "resume.md", md)

    def load_resume(self) -> dict | None:
        return self._read_json(self.root / "resume.json")

    def resume_text(self) -> str:
        path = self.raw_dir / "resume.txt"
        return path.read_text(encoding="utf-8") if path.exists() else ""

    def resume_md(self) -> str:
        path = self.root / "resume.md"
        return path.read_text(encoding="utf-8") if path.exists() else ""

    # ------------------------------------------------------------------ jobs
    def list_jobs(self) -> list[dict]:
        jobs = [self._read_json(p) for p in self.jobs_dir.glob("job_*.json")]
        return sorted((j for j in jobs if j), key=lambda j: j["number"])

    def next_job_number(self) -> int:
        return max((j["number"] for j in self.list_jobs()), default=0) + 1

    def load_job(self, job_id: str) -> dict:
        self._check_job_id(job_id)
        job = self._read_json(self.jobs_dir / f"{job_id}.json")
        if not job:
            raise NotFound(f"Job '{job_id}' not found.")
        return job

    def save_job(self, job: dict, md: str) -> None:
        with self.lock:
            self._write_json(self.jobs_dir / f"{job['id']}.json", job)
            self._write(self.jobs_dir / f"{job['id']}.md", md)

    def save_job_raw(self, job_id: str, text: str) -> None:
        self._write(self.raw_dir / f"{job_id}.txt", text)

    def job_md(self, job_id: str) -> str:
        self._check_job_id(job_id)
        path = self.jobs_dir / f"{job_id}.md"
        if not path.exists():
            raise NotFound(f"Job '{job_id}' not found.")
        return path.read_text(encoding="utf-8")

    def job_raw(self, job_id: str) -> str:
        self._check_job_id(job_id)
        path = self.raw_dir / f"{job_id}.txt"
        return path.read_text(encoding="utf-8") if path.exists() else ""

    def delete_job(self, job_id: str) -> None:
        self.load_job(job_id)
        with self.lock:
            for path in (self.jobs_dir / f"{job_id}.json", self.jobs_dir / f"{job_id}.md", self.raw_dir / f"{job_id}.txt"):
                path.unlink(missing_ok=True)

    # ------------------------------------------------------------------ index
    def write_index(self, md: str) -> None:
        with self.lock:
            self._write(self.root / "index.md", md)

    def read_index(self) -> str:
        path = self.root / "index.md"
        return path.read_text(encoding="utf-8") if path.exists() else ""

    # ------------------------------------------------------------------ chats
    def load_chat(self, chat_id: str) -> dict | None:
        if not _CHAT_ID.match(chat_id):
            return None
        return self._read_json(self.chats_dir / f"{chat_id}.json")

    def save_chat(self, chat: dict, md: str) -> None:
        with self.lock:
            self._write_json(self.chats_dir / f"{chat['id']}.json", chat)
            self._write(self.chats_dir / f"{chat['id']}.md", md)
