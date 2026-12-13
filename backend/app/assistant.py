"""The three flows of the app: resume upload, job upload, chat.

LLM calls per action:
- resume:  1 call  (validate + extract)            + 1 re-compare per existing job
- job:     2 calls (validate + extract, compare)
- chat:    1 call when the router answers directly (off-topic, blocked, greeting)
           2 calls otherwise (route, answer)
"""
import hashlib
import logging
import uuid
from datetime import date, datetime, timezone

from . import experience, guard, prompts, render, scoring
from .config import Settings
from .errors import Conflict, RejectedContent
from .llm import GeminiLLM, LLMError
from .schemas import JobExtraction, MatchAnalysis, ResumeExtraction, RouteDecision, RouteIntent
from .store import Store

log = logging.getLogger(__name__)

BLOCKED_REPLY = (
    "I can't help with that. I can answer questions about your resume and the jobs you added, "
    "for example *\"What skills am I missing for Job #1?\"* or *\"Which job fits me best?\"*"
)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _hash(text: str) -> str:
    return hashlib.sha256(" ".join(text.split()).lower().encode()).hexdigest()[:16]


class CareerAssistant:
    def __init__(self, store: Store, llm: GeminiLLM, settings: Settings):
        self.store = store
        self.llm = llm
        self.settings = settings

    # ================================================================== resume
    def upload_resume(self, text: str, source: str) -> dict:
        text = guard.check_document(text, "resume", self.settings)
        result = self.llm.generate_json(
            "resume_extract", prompts.RESUME_SYSTEM,
            f"TODAY: {date.today().isoformat()}\n\n{prompts.wrap('RESUME', text)}", ResumeExtraction
        )
        if not result.is_resume:
            raise RejectedContent(f"This doesn't look like a resume: {result.rejection_reason or 'unsupported content'}")

        profile = result.model_dump(mode="json", exclude={"is_resume", "rejection_reason"})
        # Date math in code, not by the LLM (it miscounted in testing). Keep the LLM value only as a fallback.
        computed = experience.total_experience(profile["experience"], date.today())
        if computed:
            profile["total_experience"] = computed
        # Flat skill list for the UI chips, derived in code from the grouped skills section.
        profile["skills"] = list(dict.fromkeys(s for g in profile["skill_groups"] for s in g["skills"] if s.strip()))
        record = {"uploaded_at": _now(), "source": source, "text_hash": _hash(text), "profile": profile}
        structured = render.resume_md(record)
        record["coverage"] = round(render.coverage(text, structured), 3)  # how much of the resume survived
        if record["coverage"] < 0.95:
            log.warning("Resume structure kept only %.0f%% of words; original text appended", record["coverage"] * 100)
        self.store.save_resume(record, text, render.resume_md(record, original_text=text))

        # A new resume makes every existing comparison stale: re-run them.
        reanalysed, failed = 0, 0
        for job in self.store.list_jobs():
            self._analyse(job)
            self.store.save_job(job, render.job_md(job))
            if job.get("analysis"):
                reanalysed += 1
            else:
                failed += 1
        self._rebuild_index()
        return {**record, "markdown": self.store.resume_md(), "jobs_reanalysed": reanalysed, "jobs_failed": failed}

    def get_resume(self) -> dict | None:
        resume = self.store.load_resume()
        if resume:
            resume["markdown"] = self.store.resume_md()
        return resume

    # ================================================================== jobs
    def add_job(self, text: str, source: str) -> dict:
        if not self.store.load_resume():
            raise Conflict("Upload your resume first, then add jobs.")
        text = guard.check_document(text, "job description", self.settings)
        text_hash = _hash(text)
        with self.store.lock:
            for existing in self.store.list_jobs():
                if existing.get("text_hash") == text_hash:
                    raise Conflict(f"This job description was already added as Job #{existing['number']}.")

        result = self.llm.generate_json("job_extract", prompts.JOB_SYSTEM, prompts.wrap("JOB", text), JobExtraction)
        if not result.is_job_description:
            raise RejectedContent(
                f"This doesn't look like a job description: {result.rejection_reason or 'unsupported content'}"
            )
        if not result.requirements:
            raise RejectedContent("No requirements could be found in this job description.")

        with self.store.lock:  # number assignment + first save must not interleave
            number = self.store.next_job_number()
            job = {
                "id": f"job_{number:03d}",
                "number": number,
                "created_at": _now(),
                "source": source,
                "text_hash": text_hash,
                "extraction": result.model_dump(mode="json", exclude={"is_job_description", "rejection_reason"}),
                "analysis": None,
                "analysis_error": None,
            }
            self.store.save_job_raw(job["id"], text)
            self.store.save_job(job, render.job_md(job))

        self._analyse(job)  # a failed comparison keeps the job; it can be re-run later
        self.store.save_job(job, render.job_md(job))
        self._rebuild_index()
        return self._job_view(job)

    def reanalyse_job(self, job_id: str) -> dict:
        if not self.store.load_resume():
            raise Conflict("Upload your resume first.")
        job = self.store.load_job(job_id)
        self._analyse(job)
        self.store.save_job(job, render.job_md(job))
        self._rebuild_index()
        return self._job_view(job)

    def list_jobs(self) -> list[dict]:
        return [self._job_summary(j) for j in self.store.list_jobs()]

    def get_job(self, job_id: str) -> dict:
        return self._job_view(self.store.load_job(job_id))

    def delete_job(self, job_id: str) -> None:
        self.store.delete_job(job_id)
        self._rebuild_index()

    def _analyse(self, job: dict) -> None:
        """Compare resume vs job; stores the result (or the error) on the job dict."""
        resume_text = self.store.resume_text()
        resume = self.store.load_resume()
        ex = job["extraction"]
        numbered = "\n".join(
            f"{n}. [{r['importance']}] {r['text']}" for n, r in enumerate(ex["requirements"], start=1)
        )
        job_block = (
            f"Role: {ex['role']}\nCompany: {ex['company']}\nExperience required: {ex['experience_required'] or '-'}\n\n"
            f"Numbered requirements:\n{numbered}"
        )
        exp = (resume or {}).get("profile", {}).get("total_experience") or "unknown"
        user = (
            f"TODAY: {date.today().isoformat()}\n"
            f"CANDIDATE TOTAL EXPERIENCE (computed by code from the resume dates; use it for years requirements): {exp}\n\n"
            f"{prompts.wrap('JOB', job_block)}\n\n{prompts.wrap('RESUME', resume_text)}"
        )
        try:
            raw = self.llm.generate_json("job_compare", prompts.COMPARE_SYSTEM, user, MatchAnalysis)
        except LLMError as exc:
            log.warning("Comparison failed for %s: %s", job["id"], exc)
            job["analysis_error"] = str(exc)
            return
        job["analysis"] = scoring.finalize(raw, ex["requirements"], resume_text)
        job["analysis_error"] = None
        job["analysed_at"] = _now()
        job["resume_hash"] = resume["text_hash"] if resume else None

    def _rebuild_index(self) -> None:
        self.store.write_index(render.index_md(self.store.load_resume(), self.store.list_jobs()))

    @staticmethod
    def _job_summary(job: dict) -> dict:
        an = job.get("analysis")
        return {
            "id": job["id"],
            "number": job["number"],
            "company": job["extraction"]["company"],
            "role": job["extraction"]["role"],
            "source": job["source"],
            "created_at": job["created_at"],
            "score": an["score"] if an else None,
            "label": an["label"] if an else None,
            "counts": an["counts"] if an else None,
            "analysis_error": job.get("analysis_error"),
        }

    def _job_view(self, job: dict) -> dict:
        return {**self._job_summary(job), "extraction": job["extraction"], "analysis": job.get("analysis"),
                "markdown": self.store.job_md(job["id"])}

    # ================================================================== chat
    def chat(self, chat_id: str | None, message: str) -> dict:
        message = guard.check_chat_message(message, self.settings)
        chat = (self.store.load_chat(chat_id) if chat_id else None) or {
            "id": uuid.uuid4().hex[:12], "created_at": _now(), "turns": []
        }
        history = self._history_text(chat)
        jobs = {j["id"]: j for j in self.store.list_jobs()}
        resume = self.store.load_resume()

        jobs_used: list[str] = []
        if guard.looks_like_injection(message):  # free, no LLM call
            intent, reply = "blocked", BLOCKED_REPLY
        else:
            route = self._route(message, history, jobs, resume)
            intent = route.intent.value
            if route.intent != RouteIntent.answer:
                reply = route.reply.strip() or BLOCKED_REPLY
            else:
                jobs_used = [j for j in dict.fromkeys(route.job_ids) if j in jobs]
                if route.needs_resume and not resume:
                    reply = "Please upload your resume first, then I can answer questions about your fit."
                else:
                    question = route.standalone_question.strip() or message
                    reply = self._answer(question, message, history, jobs_used, jobs, route.needs_resume)

        chat["turns"].append({"at": _now(), "user": message, "assistant": reply, "intent": intent, "jobs_used": jobs_used})
        self.store.save_chat(chat, render.chat_md(chat))
        return {
            "chat_id": chat["id"],
            "reply": reply,
            "intent": intent,
            "jobs_used": [
                {"id": jid, "number": jobs[jid]["number"], "title": render.job_title(jobs[jid])} for jid in jobs_used
            ],
        }

    def get_chat(self, chat_id: str) -> dict | None:
        return self.store.load_chat(chat_id)

    def _history_text(self, chat: dict) -> str:
        turns = chat["turns"][-self.settings.chat_memory_turns:]
        return "\n".join(
            f"User: {t['user']}\nAssistant: {t['assistant'][:600]}" for t in turns
        ) or "(no previous messages)"

    def _route(self, message: str, history: str, jobs: dict, resume: dict | None) -> RouteDecision:
        job_lines = "\n".join(
            f"- id={j['id']} | Job #{j['number']} | {render.job_title(j)}" for j in jobs.values()
        ) or "(no jobs added yet)"
        user = (
            f"Resume uploaded: {'yes' if resume else 'no'}\n"
            f"Jobs the user applied to:\n{job_lines}\n\n"
            f"Recent conversation:\n{prompts.wrap('HISTORY', history)}\n\n"
            f"New user message:\n{prompts.wrap('MESSAGE', message)}"
        )
        return self.llm.generate_json("chat_route", prompts.ROUTER_SYSTEM, user, RouteDecision)

    def _answer(self, question: str, original: str, history: str, job_ids: list[str], jobs: dict,
                needs_resume: bool) -> str:
        parts = []
        if needs_resume:
            parts.append(self.store.resume_md())
        for jid in job_ids:
            md = self.store.job_md(jid)
            parts.append(md.split("\n## Source")[0])  # the raw-JD link is useless to the model
        context = "\n\n---\n\n".join(parts) or "(No resume or job data needed for this question.)"
        if not job_ids and jobs:
            context += "\n\nJobs on file: " + "; ".join(f"Job #{j['number']} ({render.job_title(j)})" for j in jobs.values())
        user = (
            f"{prompts.wrap('CONTEXT', context)}\n\n"
            f"Recent conversation:\n{prompts.wrap('HISTORY', history)}\n\n"
            f"Question:\n{prompts.wrap('QUESTION', f'{question}\n(The user typed: {original})')}"
        )
        return self.llm.generate_text("chat_answer", prompts.ANSWER_SYSTEM, user)
