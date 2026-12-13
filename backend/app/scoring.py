"""Deterministic post-processing of the LLM's resume-vs-job comparison.

The LLM only labels each requirement (met / related / missing + evidence). The code:
1. verifies every evidence quote really exists in the resume (anti-hallucination),
2. takes importance from the JD extraction (not from the comparison call),
3. computes the score with fixed weights, so the same labels always give the same score.
"""
import re

from .schemas import MatchAnalysis, MatchStatus

STATUS_POINTS = {"met": 1.0, "related": 0.5, "missing": 0.0}
IMPORTANCE_WEIGHT = {"must_have": 2.0, "nice_to_have": 1.0}
MISSING_MUST_HAVE_CAP = 59  # a job with a missing must-have can never look like a good fit
DOWNGRADE = {"met": "related", "related": "missing", "missing": "missing"}


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9+#.]+", " ", text.lower())).strip()


def evidence_in_resume(evidence: str, resume_text: str) -> bool:
    """True if the quote appears in the resume (ignoring case, punctuation and spacing).

    Falls back to a token check (>= 80% of the quote's words present) because PDF
    extraction often breaks lines and spacing inside a phrase.
    """
    ev = _normalize(evidence)
    if not ev:
        return False
    resume = _normalize(resume_text)
    if ev in resume:
        return True
    words = [w for w in ev.split() if len(w) > 2]
    if not words:
        return False
    resume_words = set(resume.split())
    return sum(w in resume_words for w in words) / len(words) >= 0.8


def fit_label(score: int | None) -> str:
    if score is None:
        return "Not scored"
    if score >= 80:
        return "Strong fit"
    if score >= 60:
        return "Good fit"
    if score >= 40:
        return "Partial fit"
    return "Weak fit"


def finalize(analysis: MatchAnalysis, requirements: list[dict], resume_text: str) -> dict:
    by_number = {m.requirement_number: m for m in analysis.requirements}
    items = []
    for number, req in enumerate(requirements, start=1):
        match = by_number.get(number)
        status = match.status.value if match else MatchStatus.missing.value
        evidence = (match.evidence if match else "").strip()
        explanation = (match.explanation if match else "Not assessed by the model.").strip()
        via = match.related_via.value if match else "not_applicable"
        if status == "related" and via in ("not_applicable", "similar_work_only"):
            # 'Related' must name a real parent (platform, field, family) or thin evidence; similar work is not enough.
            status = "missing"
            explanation = f"{explanation} (Only similar work, no broader skill named, so counted as missing.)"
        verified = True
        if status != "missing":
            verified = evidence_in_resume(evidence, resume_text)
            if not verified:
                status = DOWNGRADE[status]
                explanation = f"{explanation} (Evidence could not be found in the resume, so the status was lowered.)"
        items.append({
            "number": number,
            "requirement": req["text"],
            "importance": req["importance"],
            "status": status,
            "evidence": evidence if status != "missing" else "",
            "explanation": explanation,
            "related_via": via if status == "related" else None,
            "evidence_verified": verified,
        })

    score = None
    if items:
        total = sum(IMPORTANCE_WEIGHT[i["importance"]] for i in items)
        got = sum(IMPORTANCE_WEIGHT[i["importance"]] * STATUS_POINTS[i["status"]] for i in items)
        score = round(100 * got / total)
    missing_must = [i["requirement"] for i in items if i["status"] == "missing" and i["importance"] == "must_have"]
    if score is not None and missing_must:
        score = min(score, MISSING_MUST_HAVE_CAP)

    return {
        "score": score,
        "label": fit_label(score),
        "counts": {s: sum(i["status"] == s for i in items) for s in ("met", "related", "missing")},
        "missing_must_have": missing_must,
        "candidate_experience": analysis.candidate_experience,
        "requirements": items,
        "strengths": analysis.strengths,
        "gaps": analysis.gaps,
        "resume_tips": analysis.resume_tips,
        "interview_prep": analysis.interview_prep,
        "summary": analysis.summary,
    }
