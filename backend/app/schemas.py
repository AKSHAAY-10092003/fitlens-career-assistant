"""Structured-output schemas for every LLM call.

Gemini is forced to answer in exactly these shapes (response_schema), and pydantic
validates the result. Fields have no defaults on purpose: every field must come back.
"""
from enum import Enum

from pydantic import BaseModel


# ----------------------------------------------------------------- resume
# The resume is re-organised, not summarised: every bullet is kept word for word.
class SkillGroup(BaseModel):
    category: str
    skills: list[str]


class SubProject(BaseModel):
    name: str
    stack: str
    bullets: list[str]


class ExperienceItem(BaseModel):
    company: str
    role: str
    location: str
    duration: str
    description: str
    bullets: list[str]
    sub_projects: list[SubProject]


class ProjectItem(BaseModel):
    name: str
    stack: str
    bullets: list[str]


class EducationItem(BaseModel):
    institution: str
    degree: str
    location: str
    grade: str
    period: str


class OtherSection(BaseModel):
    title: str
    items: list[str]


class ResumeExtraction(BaseModel):
    is_resume: bool
    rejection_reason: str
    name: str
    headline: str
    location: str
    summary: str
    total_experience: str
    skill_groups: list[SkillGroup]
    experience: list[ExperienceItem]
    projects: list[ProjectItem]
    education: list[EducationItem]
    certifications: list[str]
    languages: list[str]
    other_sections: list[OtherSection]


# ----------------------------------------------------------------- job description
class Importance(str, Enum):
    must_have = "must_have"
    nice_to_have = "nice_to_have"


class JobRequirement(BaseModel):
    text: str
    importance: Importance


class JobExtraction(BaseModel):
    is_job_description: bool
    rejection_reason: str
    company: str
    role: str
    location: str
    experience_required: str
    summary: str
    responsibilities: list[str]
    requirements: list[JobRequirement]


# ----------------------------------------------------------------- resume vs job
class MatchStatus(str, Enum):
    met = "met"
    related = "related"
    missing = "missing"


class RelatedVia(str, Enum):
    """Why a requirement counts as 'related'. Field order below makes the model reason before deciding."""

    not_applicable = "not_applicable"  # status is met or missing
    platform_or_vendor = "platform_or_vendor"  # AWS -> AWS Glue
    field_or_discipline = "field_or_discipline"  # Machine Learning -> scikit-learn
    language_or_framework_family = "language_or_framework_family"  # React -> Next.js
    thin_evidence = "thin_evidence"  # 1.5 years against "2+ years"
    similar_work_only = "similar_work_only"  # ETL pipelines -> Spark: NOT enough, becomes missing


class RequirementMatch(BaseModel):
    requirement_number: int
    evidence: str
    explanation: str
    related_via: RelatedVia
    status: MatchStatus


class MatchAnalysis(BaseModel):
    candidate_experience: str
    requirements: list[RequirementMatch]
    strengths: list[str]
    gaps: list[str]
    resume_tips: list[str]
    interview_prep: list[str]
    summary: str


# ----------------------------------------------------------------- chat router
class RouteIntent(str, Enum):
    answer = "answer"
    direct_reply = "direct_reply"
    blocked = "blocked"


class RouteDecision(BaseModel):
    intent: RouteIntent
    reply: str
    job_ids: list[str]
    needs_resume: bool
    standalone_question: str
