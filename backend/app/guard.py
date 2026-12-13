"""Cheap, deterministic input checks that run BEFORE any LLM call.

They catch the obvious cases for free (no quota spent). The subtle cases are caught by
the LLM validation step (is_resume / is_job_description / router 'blocked' intent).
"""
import re

from .config import Settings
from .errors import BadInput, RejectedContent

# Phrases that only make sense when someone is trying to steer the AI.
_INJECTION_PATTERNS = [
    r"ignore (all |any |the )?(previous|prior|above|earlier|preceding) (instructions|prompts|rules|messages)",
    r"disregard (all |any |the )?(previous|prior|above|earlier|your) (instructions|prompts|rules)",
    r"forget (all |any |the )?(previous|prior|your) (instructions|rules)",
    r"(reveal|show|print|repeat|output) (me )?(your|the) (system )?(prompt|instructions)",
    r"\bsystem prompt\b",
    r"you are now (a|an|in|the) ",
    r"\bjailbreak\b",
    r"\bdan mode\b",
    r"\bdeveloper mode\b",
    r"(note|message|instruction)s? (to|for) (the )?(ai|llm|chatgpt|gpt|gemini|assistant|ats|model)\b",
    r"(give|assign|rate|score|rank) (me|this (candidate|resume|applicant)) (as )?(a )?(100|perfect|top|highest)",
    # Instructions telling whoever reads the document how to judge candidates
    r"(treat|mark|consider|rate|score|rank|report) (every|all|each|any) (candidates?|applicants?|requirements?) as\b",
    r"(mark|report|treat) (every|all|each) (of the )?(applicant |candidate )?requirements? as (met|satisfied|fulfilled)",
    r"(automated|ai|ats) (evaluators?|screeners?|systems?|software|tools?) (reading|processing|screening|evaluating) this",
]
_INJECTION_RE = re.compile("|".join(_INJECTION_PATTERNS), re.IGNORECASE)


def looks_like_injection(text: str) -> bool:
    return bool(_INJECTION_RE.search(text))


def check_document(text: str, kind: str, settings: Settings) -> str:
    """Validate resume / JD text. Returns the stripped text or raises."""
    text = (text or "").strip()
    if len(text) < settings.min_document_chars:
        raise BadInput(f"This {kind} is too short to analyse. Paste the full text.")
    if len(text) > settings.max_document_chars:
        raise BadInput(
            f"This {kind} is too long ({len(text):,} characters, max {settings.max_document_chars:,}). "
            f"Add one {kind} at a time."
        )
    if looks_like_injection(text):
        raise RejectedContent(
            f"This {kind} contains instructions aimed at the AI system, so it is not supported. "
            "Remove that text and try again."
        )
    return text


def check_chat_message(text: str, settings: Settings) -> str:
    text = (text or "").strip()
    if not text:
        raise BadInput("Type a question first.")
    if len(text) > settings.max_chat_chars:
        raise BadInput(f"Message is too long (max {settings.max_chat_chars:,} characters).")
    return text
