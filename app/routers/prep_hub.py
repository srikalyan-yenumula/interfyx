"""Prep Hub API routes."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.models.user import User
from app.schemas.prep_hub import (
    CompanyListResponse,
    FilterMetadataResponse,
    ThemePageResponse,
    ThemeProblemsPageResponse,
    TopicListResponse,
)
from app.services.prep_hub_service import (
    DEFAULT_COMPANY_LIMIT,
    DEFAULT_PROBLEM_LIMIT,
    DEFAULT_THEME_LIMIT,
    DEFAULT_THEME_PROBLEM_LIMIT,
    get_company_topic_context,
    get_filter_metadata,
    get_theme_page,
    get_theme_problems_page,
    list_companies,
    list_company_topics,
    parse_csv_param,
)
from app.utils.security import get_optional_current_user

router = APIRouter(prefix="/api/prep-hub", tags=["Prep Hub"])


def _ensure_company_topic(company_slug: str, topic_slug: str) -> None:
    company_name, topic_name, dataset = get_company_topic_context(company_slug, topic_slug)
    if not company_name:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Company not found",
        )
    if not topic_name:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Topic not found",
        )
    if not dataset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Topic data not found",
        )


@router.get("/companies", response_model=CompanyListResponse)
async def list_prep_hub_companies(
    search: str | None = Query(None),
    offset: int = Query(0, ge=0),
    limit: int = Query(DEFAULT_COMPANY_LIMIT, ge=1),
):
    return list_companies(search=search, offset=offset, limit=limit)


@router.get("/companies/{company_slug}/topics", response_model=TopicListResponse)
async def list_prep_hub_company_topics(company_slug: str):
    payload = list_company_topics(company_slug)
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Company not found",
        )
    return payload


@router.get("/{company_slug}/{topic_slug}/filters", response_model=FilterMetadataResponse)
async def prep_hub_filters(
    company_slug: str,
    topic_slug: str,
    current_user: Optional[User] = Depends(get_optional_current_user),
):
    _ensure_company_topic(company_slug, topic_slug)
    payload = get_filter_metadata(
        company_slug,
        topic_slug,
        guest_mode=current_user is None,
    )
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Topic data not found",
        )
    return payload


@router.get("/{company_slug}/{topic_slug}/themes", response_model=ThemePageResponse)
async def prep_hub_themes(
    company_slug: str,
    topic_slug: str,
    category: str | None = Query("all"),
    themes: str | None = Query(None),
    roles: str | None = Query(None),
    difficulty: str | None = Query("all"),
    frequency: float | None = Query(None, ge=0),
    sort_by_weight: bool = Query(False),
    offset: int = Query(0, ge=0),
    limit: int = Query(DEFAULT_THEME_LIMIT, ge=1),
    problem_limit: int = Query(DEFAULT_THEME_PROBLEM_LIMIT, ge=1),
    current_user: Optional[User] = Depends(get_optional_current_user),
):
    _ensure_company_topic(company_slug, topic_slug)
    payload = get_theme_page(
        company_slug=company_slug,
        topic_slug=topic_slug,
        category=category,
        themes=parse_csv_param(themes),
        roles=parse_csv_param(roles),
        difficulty=difficulty,
        frequency=frequency,
        sort_by_weight=sort_by_weight,
        offset=offset,
        limit=limit,
        problem_limit=problem_limit,
        guest_mode=current_user is None,
    )
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Topic data not found",
        )
    return payload


@router.get(
    "/{company_slug}/{topic_slug}/themes/{theme_slug}/problems",
    response_model=ThemeProblemsPageResponse,
)
async def prep_hub_theme_problems(
    company_slug: str,
    topic_slug: str,
    theme_slug: str,
    roles: str | None = Query(None),
    difficulty: str | None = Query("all"),
    offset: int = Query(0, ge=0),
    limit: int = Query(DEFAULT_PROBLEM_LIMIT, ge=1),
    current_user: Optional[User] = Depends(get_optional_current_user),
):
    _ensure_company_topic(company_slug, topic_slug)
    payload = get_theme_problems_page(
        company_slug=company_slug,
        topic_slug=topic_slug,
        theme_slug=theme_slug,
        roles=parse_csv_param(roles),
        difficulty=difficulty,
        offset=offset,
        limit=limit,
        guest_mode=current_user is None,
    )
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Theme not found",
        )
    return payload
