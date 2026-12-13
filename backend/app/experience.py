"""Total experience computed in code from the job date ranges (LLMs are unreliable at date math).

Handles "Jul 2024 - Present", "Sep 2024 – Jan 2025", "06/2023 - 08/2024", "2019 - 2023".
Months are counted inclusively (Jan-Jun = 6 months), overlapping jobs are not double counted, and
internships are reported separately.
"""
import re
from datetime import date

_MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}
_POINT = re.compile(
    r"(?P<present>present|current|now|till date|to date|today)"
    r"|(?P<mon>[a-z]{3,9})\.?\s*'?(?P<year>\d{4})"
    r"|(?P<num>\d{1,2})[/.-](?P<year2>\d{4})"
    r"|(?P<year3>\d{4})",
    re.IGNORECASE,
)
_INTERN = re.compile(r"\bintern(ship)?\b|\btrainee\b|\bapprentice", re.IGNORECASE)


def _points(duration: str, today: date) -> list[int]:
    """Month indexes (year*12 + month-1) found in a duration string, in order."""
    found = []
    for m in _POINT.finditer(duration or ""):
        if m["present"]:
            found.append(today.year * 12 + today.month - 1)
        elif m["mon"] and m["mon"][:3].lower() in _MONTHS:
            found.append(int(m["year"]) * 12 + _MONTHS[m["mon"][:3].lower()] - 1)
        elif m["num"] and 1 <= int(m["num"]) <= 12:
            found.append(int(m["year2"]) * 12 + int(m["num"]) - 1)
        elif m["year3"]:
            found.append(int(m["year3"]) * 12)  # year only: from January
    return found


def months_in(duration: str, today: date) -> set[int]:
    pts = _points(duration, today)
    if len(pts) < 2 or pts[1] < pts[0]:
        return set()
    return set(range(pts[0], pts[1] + 1))


def _fmt(months: int) -> str:
    years, rest = divmod(months, 12)
    parts = []
    if years:
        parts.append(f"{years} year{'s' if years > 1 else ''}")
    if rest:
        parts.append(f"{rest} month{'s' if rest > 1 else ''}")
    return " ".join(parts) or "less than a month"


def total_experience(experience: list[dict], today: date) -> str:
    """'about 2 years 6 months + 6 months internship', or '' if no dates could be read."""
    full, intern = set(), set()
    for job in experience:
        months = months_in(job.get("duration", ""), today)
        is_intern = bool(_INTERN.search(f"{job.get('role', '')} {job.get('company', '')}"))
        (intern if is_intern else full).update(months)
    intern -= full  # a month already counted as full-time is not counted again
    if not full and not intern:
        return ""
    text = f"about {_fmt(len(full))}" if full else "no full-time experience"
    if intern:
        text += f" + {_fmt(len(intern))} internship"
    return text
