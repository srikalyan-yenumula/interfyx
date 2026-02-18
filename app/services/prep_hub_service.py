"""Service helpers for Prep Hub APIs and page payloads."""
from __future__ import annotations

from typing import Any

from app.data.prep_hub_data import (
    get_company_catalog,
    get_company_name,
    get_company_topics,
    get_prepared_topic_dataset,
    get_topic_name,
)

CATEGORY_ORDER = ("all", "dominant", "secondary", "rare", "additional")
SECTION_ORDER = ("dominant", "secondary", "rare", "additional")
SECTION_LABELS = {
    "dominant": "Dominant Themes",
    "secondary": "Secondary Themes",
    "rare": "Rare Themes",
    "additional": "Additional Themes",
}

DEFAULT_COMPANY_LIMIT = 20
MAX_COMPANY_LIMIT = 100
DEFAULT_THEME_LIMIT = 12
MAX_THEME_LIMIT = 50
DEFAULT_THEME_PROBLEM_LIMIT = 8
MAX_THEME_PROBLEM_LIMIT = 25
DEFAULT_PROBLEM_LIMIT = 15
MAX_PROBLEM_LIMIT = 100
GUEST_LOCK_COMPANY = "tcs"
GUEST_LOCK_TOPIC = "dsa-questions"
GUEST_UNLOCKED_THEME = "Mathematical"


def _clamp(value: int, *, min_value: int, max_value: int, default: int) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    return max(min_value, min(parsed, max_value))


def _safe_offset(value: int | None) -> int:
    try:
        parsed = int(value or 0)
    except (TypeError, ValueError):
        return 0
    return max(0, parsed)


def parse_csv_param(value: str | None) -> list[str]:
    if not value:
        return []
    deduped: list[str] = []
    seen: set[str] = set()
    for item in value.split(","):
        token = item.strip()
        if not token or token in seen:
            continue
        deduped.append(token)
        seen.add(token)
    return deduped


def get_company_topic_context(
    company_slug: str, topic_slug: str
) -> tuple[str | None, str | None, dict[str, Any] | None]:
    company_name = get_company_name(company_slug)
    topic_name = get_topic_name(topic_slug)
    dataset = get_prepared_topic_dataset(company_slug, topic_slug)
    return company_name, topic_name, dataset


def list_companies(search: str | None, offset: int | None, limit: int | None) -> dict[str, Any]:
    normalized_search = str(search or "").strip().lower()
    full_list = get_company_catalog()
    filtered = [
        item
        for item in full_list
        if not normalized_search or normalized_search in str(item.get("name", "")).lower()
    ]

    safe_offset = _safe_offset(offset)
    safe_limit = _clamp(
        limit if limit is not None else DEFAULT_COMPANY_LIMIT,
        min_value=1,
        max_value=MAX_COMPANY_LIMIT,
        default=DEFAULT_COMPANY_LIMIT,
    )
    items = filtered[safe_offset : safe_offset + safe_limit]
    return {
        "items": items,
        "offset": safe_offset,
        "limit": safe_limit,
        "total": len(filtered),
        "has_more": safe_offset + safe_limit < len(filtered),
    }


def list_company_topics(company_slug: str) -> dict[str, Any] | None:
    company_name = get_company_name(company_slug)
    if not company_name:
        return None
    items = get_company_topics(company_slug)
    return {
        "company_slug": company_slug,
        "company_name": company_name,
        "items": items,
    }


def _is_guest_tcs_dsa_math_only_scope(
    *,
    company_slug: str,
    topic_slug: str,
    guest_mode: bool,
) -> bool:
    if not guest_mode:
        return False
    return (
        str(company_slug or "").strip().lower() == GUEST_LOCK_COMPANY
        and str(topic_slug or "").strip().lower() == GUEST_LOCK_TOPIC
    )


def _effective_filter_metadata(
    *,
    dataset: dict[str, Any],
    company_slug: str,
    topic_slug: str,
    guest_mode: bool,
) -> dict[str, Any]:
    filter_metadata = dataset.get(
        "filter_metadata",
        {"categories": [], "themes": [], "roles": [], "difficulties": []},
    )
    metadata = {
        "categories": [dict(item) for item in filter_metadata.get("categories", [])],
        "themes": [dict(item) for item in filter_metadata.get("themes", [])],
        "roles": [dict(item) for item in filter_metadata.get("roles", [])],
        "difficulties": [dict(item) for item in filter_metadata.get("difficulties", [])],
    }

    return metadata


def _effective_grouped_themes(
    *,
    grouped_themes: list[dict[str, Any]],
    company_slug: str,
    topic_slug: str,
    guest_mode: bool,
) -> list[dict[str, Any]]:
    if not _is_guest_tcs_dsa_math_only_scope(
        company_slug=company_slug,
        topic_slug=topic_slug,
        guest_mode=guest_mode,
    ):
        return grouped_themes

    locked_sections: list[dict[str, Any]] = []
    for section in grouped_themes:
        section_themes: list[dict[str, Any]] = []
        for theme in section.get("themes", []):
            cloned_theme = dict(theme)
            theme_name = str(cloned_theme.get("theme_name") or "").strip()
            if theme_name == GUEST_UNLOCKED_THEME:
                cloned_theme["problems"] = [
                    problem
                    for problem in theme.get("problems", [])
                    if GUEST_UNLOCKED_THEME in {str(topic) for topic in (problem.get("topics") or [])}
                ]
            else:
                cloned_theme["problems"] = []
            section_themes.append(cloned_theme)

        if not section_themes:
            continue
        locked_sections.append(
            {
                "section_slug": str(section.get("section_slug") or ""),
                "section_name": str(section.get("section_name") or SECTION_LABELS.get(str(section.get("section_slug") or ""), "Themes")),
                "themes": section_themes,
            }
        )

    return locked_sections


def get_filter_metadata(
    company_slug: str,
    topic_slug: str,
    *,
    guest_mode: bool = False,
) -> dict[str, Any] | None:
    dataset = get_prepared_topic_dataset(company_slug, topic_slug)
    if not dataset:
        return None
    return _effective_filter_metadata(
        dataset=dataset,
        company_slug=company_slug,
        topic_slug=topic_slug,
        guest_mode=guest_mode,
    )


def get_dsa_overview(company_slug: str, topic_slug: str) -> dict[str, Any] | None:
    dataset = get_prepared_topic_dataset(company_slug, topic_slug)
    if not dataset:
        return None
    return dataset.get(
        "overview",
        {
            "total_experiences": 0,
            "total_dsa_mentions": "0",
            "unique_dsa_problems": 0,
            "confidence_level": "Unknown",
        },
    )


def _resolve_filter_state(
    filter_metadata: dict[str, Any],
    category: str | None,
    themes: list[str] | None,
    roles: list[str] | None,
    difficulty: str | None,
    frequency: float | None,
    sort_by_weight: bool | None,
) -> tuple[str, list[str], list[str], str, float | None, bool]:
    valid_categories = {
        str(item.get("slug")).lower()
        for item in filter_metadata.get("categories", [])
        if item.get("slug")
    }
    normalized_category = str(category or "all").lower()
    if normalized_category not in valid_categories:
        normalized_category = "all"

    theme_order = [str(item.get("name")) for item in filter_metadata.get("themes", [])]
    valid_themes = set(theme_order)
    selected_theme_set = {item for item in (themes or []) if item in valid_themes}
    selected_themes = [name for name in theme_order if name in selected_theme_set]

    role_order = [str(item.get("name")) for item in filter_metadata.get("roles", [])]
    valid_roles = set(role_order)
    selected_role_set = {item for item in (roles or []) if item in valid_roles}
    selected_roles = [name for name in role_order if name in selected_role_set]

    valid_difficulties = {
        str(item.get("slug") or "").strip().lower()
        for item in filter_metadata.get("difficulties", [])
        if item.get("slug")
    }
    normalized_difficulty = str(difficulty or "all").strip().lower()
    if normalized_difficulty != "all" and normalized_difficulty not in valid_difficulties:
        normalized_difficulty = "all"

    normalized_frequency: float | None = None
    normalized_sort_by_weight = bool(sort_by_weight)
    try:
        parsed_frequency = float(frequency) if frequency is not None else None
    except (TypeError, ValueError):
        parsed_frequency = None
    if parsed_frequency is not None and parsed_frequency > 0:
        normalized_frequency = parsed_frequency
        normalized_category = "all"

    if normalized_sort_by_weight:
        normalized_category = "all"
        normalized_frequency = None

    return (
        normalized_category,
        selected_themes,
        selected_roles,
        normalized_difficulty,
        normalized_frequency,
        normalized_sort_by_weight,
    )


def _problem_matches_roles(problem: dict[str, Any], selected_roles: set[str]) -> bool:
    if not selected_roles:
        return True
    for role in problem.get("roles", []):
        if str(role.get("name")) in selected_roles:
            return True
    return False


def _problem_matches_difficulty(problem: dict[str, Any], selected_difficulty: str) -> bool:
    if selected_difficulty == "all":
        return True
    return str(problem.get("difficulty_slug") or "").strip().lower() == selected_difficulty


def _problem_matches_themes(problem: dict[str, Any], selected_themes: set[str]) -> bool:
    if not selected_themes:
        return True
    problem_topics = {str(topic) for topic in (problem.get("topics") or [])}
    return bool(problem_topics & selected_themes)


def _build_filtered_theme_items(
    grouped_themes: list[dict[str, Any]],
    category: str,
    selected_themes: list[str],
    selected_roles: list[str],
    selected_difficulty: str,
    selected_frequency: float | None,
    include_locked_themes: bool = False,
    unlocked_theme_name: str = GUEST_UNLOCKED_THEME,
) -> list[dict[str, Any]]:
    selected_theme_set = set(selected_themes)
    selected_role_set = set(selected_roles)

    filtered: list[dict[str, Any]] = []
    for section in grouped_themes:
        section_slug = str(section.get("section_slug") or "")
        if category != "all" and section_slug != category:
            continue

        section_name = str(section.get("section_name") or SECTION_LABELS.get(section_slug, "Themes"))
        for theme in section.get("themes", []):
            theme_name = str(theme.get("theme_name") or "Unknown")
            theme_frequency = float(theme.get("distribution_count") or 0.0)
            if selected_frequency is not None and theme_frequency < selected_frequency:
                continue
            if selected_theme_set and theme_name not in selected_theme_set:
                continue

            visible_problems = [
                problem
                for problem in theme.get("problems", [])
                if _problem_matches_roles(problem, selected_role_set)
                and _problem_matches_difficulty(problem, selected_difficulty)
            ]
            if not visible_problems:
                if not include_locked_themes or theme_name == unlocked_theme_name:
                    continue

            filtered.append(
                {
                    "section_slug": section_slug,
                    "section_name": section_name,
                    "theme_slug": str(theme.get("theme_slug") or ""),
                    "theme_name": theme_name,
                    "distribution_count": float(theme.get("distribution_count") or 0.0),
                    "distribution_count_display": str(theme.get("distribution_count_display") or "0"),
                    "problems": visible_problems,
                }
            )
    return filtered


def _build_weight_sorted_question_items(
    grouped_themes: list[dict[str, Any]],
    selected_themes: list[str],
    selected_roles: list[str],
    selected_difficulty: str,
) -> list[dict[str, Any]]:
    selected_theme_set = set(selected_themes)
    selected_role_set = set(selected_roles)
    unique_questions: dict[str, dict[str, Any]] = {}

    for section in grouped_themes:
        for theme in section.get("themes", []):
            for problem in theme.get("problems", []):
                problem_name = str(problem.get("problem_name") or "").strip()
                if not problem_name or problem_name in unique_questions:
                    continue
                if not _problem_matches_themes(problem, selected_theme_set):
                    continue
                if not _problem_matches_roles(problem, selected_role_set):
                    continue
                if not _problem_matches_difficulty(problem, selected_difficulty):
                    continue
                unique_questions[problem_name] = problem

    return sorted(
        unique_questions.values(),
        key=lambda item: (-float(item.get("total_count") or 0.0), str(item.get("problem_name") or "")),
    )


def get_theme_page(
    company_slug: str,
    topic_slug: str,
    *,
    category: str | None,
    themes: list[str] | None,
    roles: list[str] | None,
    difficulty: str | None,
    frequency: float | None,
    sort_by_weight: bool | None,
    offset: int | None,
    limit: int | None,
    problem_limit: int | None,
    guest_mode: bool = False,
) -> dict[str, Any] | None:
    dataset = get_prepared_topic_dataset(company_slug, topic_slug)
    if not dataset:
        return None

    filter_metadata = _effective_filter_metadata(
        dataset=dataset,
        company_slug=company_slug,
        topic_slug=topic_slug,
        guest_mode=guest_mode,
    )
    grouped_themes = _effective_grouped_themes(
        grouped_themes=dataset.get("grouped_themes", []),
        company_slug=company_slug,
        topic_slug=topic_slug,
        guest_mode=guest_mode,
    )
    (
        resolved_category,
        resolved_themes,
        resolved_roles,
        resolved_difficulty,
        resolved_frequency,
        resolved_sort_by_weight,
    ) = _resolve_filter_state(
        filter_metadata=filter_metadata,
        category=category,
        themes=themes,
        roles=roles,
        difficulty=difficulty,
        frequency=frequency,
        sort_by_weight=sort_by_weight,
    )
    guest_math_scope = _is_guest_tcs_dsa_math_only_scope(
        company_slug=company_slug,
        topic_slug=topic_slug,
        guest_mode=guest_mode,
    )

    safe_offset = _safe_offset(offset)
    safe_limit = _clamp(
        limit if limit is not None else DEFAULT_THEME_LIMIT,
        min_value=1,
        max_value=MAX_THEME_LIMIT,
        default=DEFAULT_THEME_LIMIT,
    )
    safe_problem_limit = _clamp(
        problem_limit if problem_limit is not None else DEFAULT_THEME_PROBLEM_LIMIT,
        min_value=1,
        max_value=MAX_THEME_PROBLEM_LIMIT,
        default=DEFAULT_THEME_PROBLEM_LIMIT,
    )

    if resolved_sort_by_weight:
        weighted_questions = _build_weight_sorted_question_items(
            grouped_themes=grouped_themes,
            selected_themes=resolved_themes,
            selected_roles=resolved_roles,
            selected_difficulty=resolved_difficulty,
        )
        question_page = weighted_questions[safe_offset : safe_offset + safe_limit]
        weight_section = {
            "section_slug": "weight",
            "section_name": "All Questions",
            "themes": [
                {
                    "theme_slug": f"weight-question-{safe_offset + index + 1}",
                    "theme_name": str(problem.get("problem_name") or "Question"),
                    "section_slug": "weight",
                    "distribution_count": float(problem.get("total_count") or 0.0),
                    "distribution_count_display": str(problem.get("total_count_display") or "0"),
                    "problems": [problem],
                    "problem_count": 1,
                    "has_more_problems": False,
                }
                for index, problem in enumerate(question_page)
            ],
        }
        sections = [weight_section] if weight_section["themes"] else []
        return {
            "sections": sections,
            "offset": safe_offset,
            "limit": safe_limit,
            "total_themes": len(weighted_questions),
            "has_more": safe_offset + safe_limit < len(weighted_questions),
            "problem_limit": safe_problem_limit,
            "applied_filters": {
                "category": "all",
                "themes": resolved_themes,
                "roles": resolved_roles,
                "difficulty": resolved_difficulty,
                "frequency": None,
                "sort_by_weight": True,
            },
        }

    filtered_theme_items = _build_filtered_theme_items(
        grouped_themes=grouped_themes,
        category=resolved_category,
        selected_themes=resolved_themes,
        selected_roles=resolved_roles,
        selected_difficulty=resolved_difficulty,
        selected_frequency=resolved_frequency,
        include_locked_themes=guest_math_scope,
        unlocked_theme_name=GUEST_UNLOCKED_THEME,
    )

    page_items = filtered_theme_items[safe_offset : safe_offset + safe_limit]

    section_map: dict[str, dict[str, Any]] = {}
    for item in page_items:
        section_slug = item["section_slug"]
        section_obj = section_map.setdefault(
            section_slug,
            {
                "section_slug": section_slug,
                "section_name": item["section_name"],
                "themes": [],
            },
        )
        problem_slice = item["problems"][:safe_problem_limit]
        section_obj["themes"].append(
            {
                "theme_slug": item["theme_slug"],
                "theme_name": item["theme_name"],
                "section_slug": section_slug,
                "distribution_count": item["distribution_count"],
                "distribution_count_display": item["distribution_count_display"],
                "problems": problem_slice,
                "problem_count": len(item["problems"]),
                "has_more_problems": len(item["problems"]) > safe_problem_limit,
            }
        )

    ordered_sections = sorted(
        section_map.values(),
        key=lambda item: SECTION_ORDER.index(item["section_slug"])
        if item["section_slug"] in SECTION_ORDER
        else len(SECTION_ORDER),
    )

    return {
        "sections": ordered_sections,
        "offset": safe_offset,
        "limit": safe_limit,
        "total_themes": len(filtered_theme_items),
        "has_more": safe_offset + safe_limit < len(filtered_theme_items),
        "problem_limit": safe_problem_limit,
        "applied_filters": {
            "category": resolved_category,
            "themes": resolved_themes,
            "roles": resolved_roles,
            "difficulty": resolved_difficulty,
            "frequency": resolved_frequency,
            "sort_by_weight": False,
        },
    }


def get_theme_problems_page(
    company_slug: str,
    topic_slug: str,
    theme_slug: str,
    *,
    roles: list[str] | None,
    difficulty: str | None,
    offset: int | None,
    limit: int | None,
    guest_mode: bool = False,
) -> dict[str, Any] | None:
    dataset = get_prepared_topic_dataset(company_slug, topic_slug)
    if not dataset:
        return None

    filter_metadata = _effective_filter_metadata(
        dataset=dataset,
        company_slug=company_slug,
        topic_slug=topic_slug,
        guest_mode=guest_mode,
    )
    role_order = [str(item.get("name")) for item in filter_metadata.get("roles", [])]
    valid_role_set = set(role_order)
    selected_role_set = {role for role in (roles or []) if role in valid_role_set}
    selected_roles = [role for role in role_order if role in selected_role_set]
    valid_difficulties = {
        str(item.get("slug") or "").strip().lower()
        for item in filter_metadata.get("difficulties", [])
        if item.get("slug")
    }
    selected_difficulty = str(difficulty or "all").strip().lower()
    if selected_difficulty != "all" and selected_difficulty not in valid_difficulties:
        selected_difficulty = "all"

    theme_lookup = dataset.get("theme_lookup", {})
    theme_entry = theme_lookup.get(theme_slug)
    if not theme_entry:
        return None

    theme = theme_entry.get("theme", {})
    if _is_guest_tcs_dsa_math_only_scope(
        company_slug=company_slug,
        topic_slug=topic_slug,
        guest_mode=guest_mode,
    ) and str(theme.get("theme_name") or "").strip() != GUEST_UNLOCKED_THEME:
        return None

    source_problems = theme.get("problems", [])
    if _is_guest_tcs_dsa_math_only_scope(
        company_slug=company_slug,
        topic_slug=topic_slug,
        guest_mode=guest_mode,
    ):
        source_problems = [
            problem
            for problem in source_problems
            if GUEST_UNLOCKED_THEME in {str(topic) for topic in (problem.get("topics") or [])}
        ]

    filtered_problems = [
        problem
        for problem in source_problems
        if _problem_matches_roles(problem, selected_role_set)
        and _problem_matches_difficulty(problem, selected_difficulty)
    ]

    safe_offset = _safe_offset(offset)
    safe_limit = _clamp(
        limit if limit is not None else DEFAULT_PROBLEM_LIMIT,
        min_value=1,
        max_value=MAX_PROBLEM_LIMIT,
        default=DEFAULT_PROBLEM_LIMIT,
    )
    problem_slice = filtered_problems[safe_offset : safe_offset + safe_limit]

    return {
        "company_slug": company_slug,
        "topic_slug": topic_slug,
        "theme_slug": theme_slug,
        "theme_name": str(theme.get("theme_name") or "Unknown"),
        "items": problem_slice,
        "offset": safe_offset,
        "limit": safe_limit,
        "total": len(filtered_problems),
        "has_more": safe_offset + safe_limit < len(filtered_problems),
        "roles": selected_roles,
        "difficulty": selected_difficulty,
    }
