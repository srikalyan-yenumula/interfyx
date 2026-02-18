"""Schemas for Prep Hub APIs."""
from typing import List

from pydantic import BaseModel


class PrepHubCompany(BaseModel):
    slug: str
    name: str
    topic_count: int


class CompanyListResponse(BaseModel):
    items: List[PrepHubCompany]
    offset: int
    limit: int
    total: int
    has_more: bool


class PrepHubTopic(BaseModel):
    slug: str
    name: str


class TopicListResponse(BaseModel):
    company_slug: str
    company_name: str
    items: List[PrepHubTopic]


class FilterCategory(BaseModel):
    slug: str
    label: str


class FilterTheme(BaseModel):
    slug: str
    name: str
    section_slug: str
    distribution_count: float
    distribution_count_display: str
    question_count: int = 0
    question_count_display: str = "0"


class FilterRole(BaseModel):
    name: str
    frequency: int
    mention_count: float = 0.0
    mention_count_display: str = "0"
    probability: float = 0.0
    probability_display: str = "0.00%"


class FilterDifficulty(BaseModel):
    slug: str
    name: str
    frequency: int


class FilterMetadataResponse(BaseModel):
    categories: List[FilterCategory]
    themes: List[FilterTheme]
    roles: List[FilterRole]
    difficulties: List[FilterDifficulty] = []


class ProblemRole(BaseModel):
    name: str
    count: float
    count_display: str


class ProblemItem(BaseModel):
    problem_name: str
    total_count: float
    total_count_display: str
    difficulty: str = "Unknown"
    difficulty_slug: str = "unknown"
    topics: List[str]
    roles: List[ProblemRole]


class ThemeCard(BaseModel):
    theme_slug: str
    theme_name: str
    section_slug: str
    distribution_count: float
    distribution_count_display: str
    problems: List[ProblemItem]
    problem_count: int
    has_more_problems: bool


class ThemeSection(BaseModel):
    section_slug: str
    section_name: str
    themes: List[ThemeCard]


class AppliedFilterState(BaseModel):
    category: str
    themes: List[str]
    roles: List[str]
    difficulty: str = "all"
    frequency: float | None = None
    sort_by_weight: bool = False


class ThemePageResponse(BaseModel):
    sections: List[ThemeSection]
    offset: int
    limit: int
    total_themes: int
    has_more: bool
    problem_limit: int
    applied_filters: AppliedFilterState


class ThemeProblemsPageResponse(BaseModel):
    company_slug: str
    topic_slug: str
    theme_slug: str
    theme_name: str
    items: List[ProblemItem]
    offset: int
    limit: int
    total: int
    has_more: bool
    roles: List[str]
    difficulty: str = "all"
