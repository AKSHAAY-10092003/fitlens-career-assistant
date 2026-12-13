"""Render the JSON records as Markdown files.

JSON is the source of truth; Markdown is the readable view for both the user and the
chat agent (the agent reads job_XXX.md files instead of raw job descriptions).
"""
import re

STATUS_ICON = {"met": "✅ Met", "related": "🟡 Related", "missing": "❌ Missing"}
IMPORTANCE_LABEL = {"must_have": "Must-have", "nice_to_have": "Nice-to-have"}


def _bullets(items: list[str], empty: str = "_None_") -> str:
    return "\n".join(f"- {i}" for i in items) if items else empty


def _cell(text: str) -> str:
    return (text or "").replace("|", "/").replace("\n", " ").strip()


def job_title(job: dict) -> str:
    ex = job["extraction"]
    company = ex.get("company") or "Unknown company"
    return f"{ex.get('role') or 'Unknown role'} at {company}"


def _content_words(text: str) -> list[str]:
    """Words that carry meaning (drops emails, phone numbers, links and very short tokens)."""
    text = re.sub(r"\S+@\S+|https?://\S+|\+?\d[\d\s-]{7,}\d", " ", text.lower())
    return [w for w in re.findall(r"[a-z0-9+#]+", text) if len(w) >= 3]


def coverage(original: str, rendered: str) -> float:
    """Share of the original resume's words that survive in the rendered Markdown (1.0 = nothing lost)."""
    words = _content_words(original)
    if not words:
        return 1.0
    kept = set(_content_words(rendered))
    # PDF line breaks glue words together ("twospeaker"); the renderer may split them, so also accept
    # a word whose letters all appear in the rendered text without spaces.
    joined = re.sub(r"[^a-z0-9+#]", "", rendered.lower())
    return sum(w in kept or w in joined for w in words) / len(words)


def resume_md(record: dict, original_text: str = "", min_coverage: float = 0.95) -> str:
    p = record["profile"]
    lines = [f"# Resume: {p['name'] or 'Candidate'}", ""]
    facts = [
        ("Headline", p["headline"]),
        ("Location", p["location"]),
        ("Total experience", p["total_experience"]),
        ("Languages", ", ".join(p.get("languages") or [])),
    ]
    lines += [f"- **{k}:** {v}" for k, v in facts if v]
    lines += [f"- **Source:** {record['source']} (uploaded {record['uploaded_at']})", ""]

    if p.get("summary"):
        lines += ["## Summary", p["summary"], ""]

    lines.append("## Skills")
    for g in p.get("skill_groups") or []:
        items = ", ".join(g["skills"])
        lines.append(f"- **{g['category']}:** {items}" if g["category"] else f"- {items}")
    if not p.get("skill_groups"):
        lines.append("_None listed_")
    lines.append("")

    lines.append("## Experience")
    for e in p.get("experience") or []:
        where = ", ".join(x for x in (e["company"], e["location"]) if x)
        lines.append(f"### {e['role']} - {where} ({e['duration']})")
        if e["description"]:
            lines.append(e["description"])
        lines.append(_bullets(e["bullets"], ""))
        for sp in e.get("sub_projects") or []:
            stack = f" (Stack: {sp['stack']})" if sp["stack"] else ""
            lines += ["", f"#### {sp['name']}{stack}", _bullets(sp["bullets"], "")]
        lines.append("")
    if not p.get("experience"):
        lines += ["_None listed_", ""]

    lines.append("## Projects")
    for pr in p.get("projects") or []:
        stack = f" (Stack: {pr['stack']})" if pr["stack"] else ""
        lines += [f"### {pr['name']}{stack}", _bullets(pr["bullets"], ""), ""]
    if not p.get("projects"):
        lines += ["_None listed_", ""]

    lines.append("## Education")
    for ed in p.get("education") or []:
        grade = ed["grade"]
        if grade and not any(k in grade.lower() for k in ("cgpa", "gpa", "grade", "%")):
            grade = f"Grade: {grade}"
        extra = " · ".join(x for x in (ed["location"], grade, ed["period"]) if x)
        lines.append(f"- {ed['degree']}, {ed['institution']}" + (f" ({extra})" if extra else ""))
    if not p.get("education"):
        lines.append("_None listed_")
    lines += ["", "## Certifications", _bullets(p.get("certifications") or []), ""]

    for sec in p.get("other_sections") or []:
        lines += [f"## {sec['title']}", _bullets(sec["items"]), ""]

    md = "\n".join(lines)
    # Safety net: if the structured version lost content, keep the original text too, so nothing is lost.
    if original_text and coverage(original_text, md) < min_coverage:
        md += (
            "\n## Original resume text\n"
            "(Added automatically because the structured version above missed some content.)\n\n"
            + original_text + "\n"
        )
    return md


def job_md(job: dict) -> str:
    ex = job["extraction"]
    an = job.get("analysis")
    lines = [f"# Job #{job['number']}: {job_title(job)}", ""]
    if an:
        c = an["counts"]
        lines.append(
            f"> **Fit score: {an['score']}/100 ({an['label']})** · "
            f"{c['met']} met · {c['related']} related · {c['missing']} missing"
        )
        lines.append("")
    elif job.get("analysis_error"):
        lines += [f"> Comparison not available: {job['analysis_error']}", ""]

    lines += [
        "## Job summary",
        f"- **Location:** {ex['location'] or '-'}",
        f"- **Experience required:** {ex['experience_required'] or '-'}",
        "",
        ex["summary"] or "",
        "",
        "### Responsibilities",
        _bullets(ex["responsibilities"]),
        "",
        "## Requirements (extracted from the job description)",
        "| # | Requirement | Importance |",
        "|---|---|---|",
    ]
    for n, r in enumerate(ex["requirements"], start=1):
        lines.append(f"| {n} | {_cell(r['text'])} | {IMPORTANCE_LABEL[r['importance']]} |")
    lines.append("")

    if an:
        lines += [
            "## Comparison with resume",
            f"**Summary:** {an['summary']}",
            "",
            f"**Candidate experience:** {an['candidate_experience'] or '-'}",
            "",
            "| # | Requirement | Importance | Status | Evidence from resume | Note |",
            "|---|---|---|---|---|---|",
        ]
        for i in an["requirements"]:
            evidence = f'"{_cell(i["evidence"])}"' if i["evidence"] else "-"
            lines.append(
                f"| {i['number']} | {_cell(i['requirement'])} | {IMPORTANCE_LABEL[i['importance']]} | "
                f"{STATUS_ICON[i['status']]} | {evidence} | {_cell(i['explanation'])} |"
            )
        lines += [
            "",
            "### Missing must-haves",
            _bullets(an["missing_must_have"]),
            "",
            "### Strengths",
            _bullets(an["strengths"]),
            "",
            "### Gaps",
            _bullets(an["gaps"]),
            "",
            "### Resume tips for this job",
            _bullets(an["resume_tips"]),
            "",
            "### Interview prep",
            _bullets(an["interview_prep"]),
            "",
        ]

    lines += ["## Source", f"Full job description: [raw/{job['id']}.txt](../raw/{job['id']}.txt)", ""]
    return "\n".join(lines)


def index_md(resume: dict | None, jobs: list[dict]) -> str:
    lines = ["# Career knowledge index", ""]
    if resume:
        lines.append(f"Candidate: [{resume['profile']['name'] or 'Resume'}](resume.md)")
    else:
        lines.append("Candidate: _no resume uploaded yet_")
    lines += ["", "## Jobs applied", ""]
    if not jobs:
        lines.append("_No jobs added yet._")
    else:
        lines += ["| # | Company | Role | Fit score | File |", "|---|---|---|---|---|"]
        for j in jobs:
            an = j.get("analysis")
            score = f"{an['score']} ({an['label']})" if an and an["score"] is not None else "-"
            ex = j["extraction"]
            lines.append(
                f"| {j['number']} | {_cell(ex['company']) or '-'} | {_cell(ex['role']) or '-'} | {score} | "
                f"[{j['id']}.md](jobs/{j['id']}.md) |"
            )
    lines.append("")
    return "\n".join(lines)


def chat_md(chat: dict) -> str:
    lines = [f"# Chat {chat['id']}", f"Started {chat['created_at']}", ""]
    for n, t in enumerate(chat["turns"], start=1):
        jobs = ", ".join(t.get("jobs_used") or []) or "none"
        lines += [
            f"## Turn {n} ({t['at']})",
            f"**User:** {t['user']}",
            "",
            f"**Assistant** _(intent: {t['intent']}, jobs used: {jobs})_:",
            "",
            t["assistant"],
            "",
        ]
    return "\n".join(lines)
