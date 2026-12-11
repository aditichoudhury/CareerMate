"""Pydantic schemas shared by routers and services."""
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field


# ---------- Master profile ----------
class Basics(BaseModel):
    name: str = ""
    email: str = ""
    phone: str = ""
    location: str = ""
    links: list[str] = Field(default_factory=list)  # linkedin, github, portfolio
    summary: str = ""


class Education(BaseModel):
    institution: str = ""
    degree: str = ""
    field: str = ""
    start: str = ""
    end: str = ""
    gpa: str = ""
    details: list[str] = Field(default_factory=list)


class Experience(BaseModel):
    company: str = ""
    title: str = ""
    location: str = ""
    start: str = ""
    end: str = ""
    bullets: list[str] = Field(default_factory=list)


class Project(BaseModel):
    name: str = ""
    link: str = ""
    tech: list[str] = Field(default_factory=list)
    bullets: list[str] = Field(default_factory=list)


class SkillGroup(BaseModel):
    category: str = "Skills"
    items: list[str] = Field(default_factory=list)


class ProfileData(BaseModel):
    basics: Basics = Field(default_factory=Basics)
    education: list[Education] = Field(default_factory=list)
    experience: list[Experience] = Field(default_factory=list)
    projects: list[Project] = Field(default_factory=list)
    skills: list[SkillGroup] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)


# ---------- JD ----------
class ParsedJD(BaseModel):
    title: str = ""
    company: str = ""
    seniority: str = ""
    required_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    responsibilities: list[str] = Field(default_factory=list)
    source: Literal["llm", "heuristic"] = "heuristic"


class JDInput(BaseModel):
    jd_text: str = Field(min_length=30)
    company: str = ""
    role: str = ""


# ---------- Tailored resume ----------
class TailoredEntry(BaseModel):
    heading: str
    subheading: str = ""
    dates: str = ""
    bullets: list[str] = Field(default_factory=list)


class TailoredResume(BaseModel):
    basics: Basics
    summary: str = ""
    experience: list[TailoredEntry] = Field(default_factory=list)
    projects: list[TailoredEntry] = Field(default_factory=list)
    education: list[TailoredEntry] = Field(default_factory=list)
    skills: list[SkillGroup] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)


class TailorRequest(JDInput):
    dry_run: bool = False
    max_bullets_per_entry: int = Field(default=4, ge=1, le=8)


class ATSIssue(BaseModel):
    severity: Literal["error", "warning", "info"]
    code: str
    message: str


class ATSReport(BaseModel):
    score: int
    issues: list[ATSIssue]
    missing_keywords: list[str] = Field(default_factory=list)


class TailorResponse(BaseModel):
    id: int
    company: str
    role: str
    match_score: float
    match_label: str
    matched_keywords: list[str]
    gaps: list[str]
    resume: TailoredResume
    cover_letter: str
    ats: ATSReport
    rewrite_mode: Literal["llm", "reorder-only"]
    rejected_rewrites: int = 0
    created_at: datetime


class VersionSummary(BaseModel):
    id: int
    company: str
    role: str
    match_score: float
    created_at: datetime


# ---------- Applications ----------
Status = Literal["applied", "oa", "interview", "rejected", "offer"]


class ApplicationIn(BaseModel):
    company: str = Field(min_length=1)
    role: str = Field(min_length=1)
    jd_link: str = ""
    date_applied: date | None = None
    resume_version_id: int | None = None
    status: Status = "applied"
    notes: str = ""


class ApplicationPatch(BaseModel):
    company: str | None = None
    role: str | None = None
    jd_link: str | None = None
    date_applied: date | None = None
    resume_version_id: int | None = None
    status: Status | None = None
    notes: str | None = None


class ApplicationOut(ApplicationIn):
    id: int
    date_applied: date
    updated_at: datetime

    model_config = {"from_attributes": True}


# ---------- Interview ----------
class IngestText(BaseModel):
    text: str = Field(min_length=40)
    company: str = ""
    role: str = ""
    source: str = "paste"


class QuestionRequest(JDInput):
    count: int = Field(default=10, ge=3, le=25)


class Question(BaseModel):
    question: str
    category: Literal["behavioral", "technical", "company-specific"]
    grounded: bool
    source_doc_ids: list[int] = Field(default_factory=list)


class EvaluateRequest(BaseModel):
    question: str
    answer: str = Field(min_length=1)
    category: str = "behavioral"
    jd_text: str = ""


class Feedback(BaseModel):
    clarity: int = Field(ge=0, le=10)
    structure: int = Field(ge=0, le=10)
    technical_accuracy: int = Field(ge=0, le=10)
    overall: float
    strengths: list[str] = Field(default_factory=list)
    improvements: list[str] = Field(default_factory=list)
    improved_answer: str = ""
    mode: Literal["llm", "heuristic"] = "llm"


class SessionIn(BaseModel):
    application_id: int | None = None
    company: str = ""
    role: str = ""
    qa: list[dict]


class SessionOut(BaseModel):
    id: int
    application_id: int | None
    company: str
    role: str
    qa: list[dict]
    overall_score: float
    created_at: datetime

    model_config = {"from_attributes": True}
