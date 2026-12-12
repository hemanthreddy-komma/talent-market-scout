"""Pydantic schemas: LLM structured outputs + the final brief."""
from typing import Literal
from pydantic import BaseModel, Field


class Intake(BaseModel):
    """Result of reading the request (and any answers so far)."""
    is_clear: bool = Field(description="True if role AND location are specific enough to search")
    questions: list[str] = Field(default_factory=list, description="1-3 targeted questions if not clear")
    role: str
    location: str
    country_code: str = Field(description="Adzuna country code: in, us, gb, au, ca, de, fr, sg ...")
    seniority: str | None = None
    remote: str | None = None
    assumptions: list[str] = Field(default_factory=list)


class SearchPlan(BaseModel):
    title_variants: list[str] = Field(description="2-4 job-title variants to search")
    where: str = Field(description="Location string for the API; may be empty for country-wide")
    country_code: str
    max_days_old: int = 30
    target_postings: int = 150
    min_relevant: int = 30


class PostingTag(BaseModel):
    id: str
    is_relevant: bool = Field(description="Is this posting really for the requested role?")
    skills: list[str] = Field(default_factory=list, description="Technical/professional skills named in the posting")


class BatchExtraction(BaseModel):
    items: list[PostingTag]


class Insight(BaseModel):
    text: str
    n_postings: int = Field(description="Number of postings behind this insight, taken from the stats")
    confidence: Literal["High", "Medium", "Low"]


class Recommendations(BaseModel):
    job_title: str
    salary_band: str
    top_skills: list[str]


class HiringOutlook(BaseModel):
    rating: Literal["Favourable", "Competitive", "Hard to fill"]
    reason: str


class MarketBriefDraft(BaseModel):
    """What the LLM writes. Run notes are added by code, not the model."""
    summary: str
    insights: list[Insight]
    recommendations: Recommendations
    outlook: HiringOutlook


class RunNotes(BaseModel):
    questions_and_answers: list[dict] = Field(default_factory=list)
    postings_fetched: int = 0
    postings_analysed: int = 0
    assumptions: list[str] = Field(default_factory=list)


class MarketBrief(MarketBriefDraft):
    run_notes: RunNotes
