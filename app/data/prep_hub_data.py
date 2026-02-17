"""Prep Hub static datasets and normalized data helpers."""
from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

def _load_json_dataset(filename: str) -> dict[str, Any]:
    path = Path(__file__).resolve().parent / filename
    with path.open("r", encoding="utf-8") as handle:
        payload: Any = json.load(handle)
    return payload if isinstance(payload, dict) else {}


TCS_DSA_DATA: dict[str, Any] = _load_json_dataset("tcs_dsa_data.json")

PREP_HUB_TOPICS: dict[str, str] = {
    "dsa-questions": "DSA Questions",
    "hr-questions": "HR Questions",
    "dbms": "DBMS",
    "oops": "OOPS",
    "cn": "CN",
    "os": "OS",
    "development": "Development",
}

DIFFICULTY_ORDER = ("easy", "medium", "hard", "unknown")
DIFFICULTY_LABELS = {
    "easy": "Easy",
    "medium": "Medium",
    "hard": "Hard",
    "unknown": "Unknown",
}


def _to_float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def format_count(value: Any) -> str:
    """Format numeric counts for compact display."""
    num = _to_float(value)
    rounded = round(num)
    if abs(num - rounded) < 1e-9:
        return str(int(rounded))
    return f"{num:.1f}"


def normalize_theme_name(theme: str) -> str:
    """Normalize theme display while preserving all-caps acronyms."""
    raw = str(theme or "").strip()
    if not raw:
        return "Unknown"

    words = raw.split()
    normalized_words: list[str] = []
    for word in words:
        if word.isupper() and len(word) > 1:
            normalized_words.append(word)
            continue

        if "-" in word:
            hyphen_parts: list[str] = []
            for part in word.split("-"):
                if part.isupper() and len(part) > 1:
                    hyphen_parts.append(part)
                else:
                    hyphen_parts.append(part[:1].upper() + part[1:].lower() if part else "")
            normalized_words.append("-".join(hyphen_parts))
            continue

        normalized_words.append(word[:1].upper() + word[1:].lower())

    return " ".join(normalized_words)


def normalize_difficulty(value: Any) -> tuple[str, str]:
    normalized = str(value or "").strip().lower()
    if normalized in {"easy", "medium", "hard"}:
        return normalized, DIFFICULTY_LABELS[normalized]
    return "unknown", DIFFICULTY_LABELS["unknown"]


def _normalize_theme_list(themes: list[Any]) -> list[str]:
    output: list[str] = []
    seen: set[str] = set()
    for theme in themes or []:
        normalized = normalize_theme_name(str(theme))
        if normalized not in seen:
            output.append(normalized)
            seen.add(normalized)
    return output


def _slugify(value: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", str(value or "").strip().lower()).strip("-")
    return base or "item"


def build_dsa_overview(data: dict[str, Any]) -> dict[str, str | int]:
    """Build summary metrics used by Prep Hub topic page."""
    return {
        "total_experiences": int(_to_float(data.get("total_experiences"))),
        "total_dsa_mentions": format_count(data.get("total_dsa_mentions")),
        "unique_dsa_problems": int(_to_float(data.get("unique_dsa_problems"))),
        "confidence_level": str(data.get("confidence_level") or "Unknown").strip().title(),
    }


def build_grouped_theme_view(data: dict[str, Any]) -> list[dict[str, Any]]:
    """Build deterministic grouped themes with normalized names and slugs."""
    problem_counts = data.get("problem_counts") or {}
    theme_distribution = data.get("theme_distribution") or {}

    normalized_distribution: dict[str, float] = defaultdict(float)
    for theme_name, count in theme_distribution.items():
        normalized_distribution[normalize_theme_name(str(theme_name))] += _to_float(count)

    normalized_problems: list[dict[str, Any]] = []
    problem_themes: set[str] = set()

    for problem_name, payload in problem_counts.items():
        payload = payload or {}
        total_count = _to_float(payload.get("total_count"))
        topics = _normalize_theme_list(payload.get("topics") or [])
        difficulty_slug, difficulty_label = normalize_difficulty(payload.get("difficulty"))
        problem_themes.update(topics)

        role_entries: list[dict[str, Any]] = []
        roles_map = payload.get("roles") or {}
        for role_name, role_count in roles_map.items():
            role_value = str(role_name or "General").strip() or "General"
            count = _to_float(role_count)
            role_entries.append(
                {
                    "name": role_value,
                    "count": count,
                    "count_display": format_count(count),
                }
            )

        if not role_entries:
            role_entries.append(
                {
                    "name": "General",
                    "count": total_count,
                    "count_display": format_count(total_count),
                }
            )

        role_entries.sort(key=lambda item: (-item["count"], item["name"]))

        normalized_problems.append(
            {
                "problem_name": str(problem_name),
                "total_count": total_count,
                "total_count_display": format_count(total_count),
                "difficulty": difficulty_label,
                "difficulty_slug": difficulty_slug,
                "topics": topics,
                "roles": role_entries,
                "role_names": sorted({role["name"] for role in role_entries}),
            }
        )

    def sort_theme_names(theme_names: list[str]) -> list[str]:
        return sorted(
            theme_names,
            key=lambda name: (-normalized_distribution.get(name, 0.0), name),
        )

    def build_theme_entries(theme_names: list[str]) -> list[dict[str, Any]]:
        entries: list[dict[str, Any]] = []
        for theme_name in sort_theme_names(theme_names):
            matching_problems = [
                problem for problem in normalized_problems if theme_name in problem["topics"]
            ]
            matching_problems.sort(
                key=lambda problem: (-problem["total_count"], problem["problem_name"])
            )
            entries.append(
                {
                    "theme_name": theme_name,
                    "distribution_count": normalized_distribution.get(theme_name, 0.0),
                    "distribution_count_display": format_count(
                        normalized_distribution.get(theme_name, 0.0)
                    ),
                    "problems": matching_problems,
                }
            )
        return entries

    sections: list[dict[str, Any]] = []
    assigned_themes: set[str] = set()
    section_specs = [
        ("dominant", "Dominant Themes", _normalize_theme_list(data.get("dominant_themes") or [])),
        (
            "secondary",
            "Secondary Themes",
            _normalize_theme_list(data.get("secondary_themes") or []),
        ),
        ("rare", "Rare Themes", _normalize_theme_list(data.get("rare_themes") or [])),
    ]

    for section_slug, section_name, theme_names in section_specs:
        assigned_themes.update(theme_names)
        themes = build_theme_entries(theme_names)
        sections.append(
            {
                "section_slug": section_slug,
                "section_name": section_name,
                "themes": themes,
            }
        )

    all_known_themes = set(normalized_distribution.keys()) | problem_themes
    additional_themes = sorted(
        [theme for theme in all_known_themes if theme not in assigned_themes],
        key=lambda name: (-normalized_distribution.get(name, 0.0), name),
    )

    if additional_themes:
        sections.append(
            {
                "section_slug": "additional",
                "section_name": "Additional Themes",
                "themes": build_theme_entries(additional_themes),
            }
        )

    used_slugs: set[str] = set()
    for section in sections:
        for theme in section.get("themes", []):
            theme_slug_base = _slugify(theme.get("theme_name", "theme"))
            theme_slug = theme_slug_base
            suffix = 2
            while theme_slug in used_slugs:
                theme_slug = f"{theme_slug_base}-{suffix}"
                suffix += 1
            used_slugs.add(theme_slug)
            theme["theme_slug"] = theme_slug
            theme["section_slug"] = section["section_slug"]

    return sections


def build_filter_metadata(data: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """Build category/theme/role/difficulty filter metadata."""
    grouped_themes = build_grouped_theme_view(data)
    categories = [
        {"slug": "all", "label": "All"},
        {"slug": "dominant", "label": "Dominant"},
        {"slug": "secondary", "label": "Secondary"},
        {"slug": "rare", "label": "Rare"},
    ]

    themes_map: dict[str, dict[str, Any]] = {}
    for section in grouped_themes:
        section_slug = section["section_slug"]
        for theme in section.get("themes", []):
            name = theme.get("theme_name", "Unknown")
            count = _to_float(theme.get("distribution_count"))
            question_count = len(theme.get("problems") or [])
            slug = str(theme.get("theme_slug") or _slugify(name))
            existing = themes_map.get(name)
            if existing is None:
                themes_map[name] = {
                    "slug": slug,
                    "name": name,
                    "section_slug": section_slug,
                    "distribution_count": count,
                    "distribution_count_display": format_count(count),
                    "question_count": question_count,
                    "question_count_display": str(question_count),
                }
            else:
                if count > existing["distribution_count"]:
                    existing["distribution_count"] = count
                    existing["distribution_count_display"] = format_count(count)
                if question_count > existing["question_count"]:
                    existing["question_count"] = question_count
                    existing["question_count_display"] = str(question_count)
                if existing["section_slug"] == "additional" and section_slug != "additional":
                    existing["section_slug"] = section_slug

    themes = sorted(
        themes_map.values(),
        key=lambda item: (-item["question_count"], -item["distribution_count"], item["name"]),
    )

    role_counts: dict[str, int] = defaultdict(int)
    role_mention_totals: dict[str, float] = defaultdict(float)
    difficulty_counts: dict[str, int] = defaultdict(int)
    problem_counts = data.get("problem_counts") or {}
    for payload in problem_counts.values():
        payload = payload or {}
        difficulty_slug, _ = normalize_difficulty(payload.get("difficulty"))
        difficulty_counts[difficulty_slug] += 1
        roles_map = payload.get("roles") or {}
        if roles_map:
            role_names: set[str] = set()
            for role_name, role_count in roles_map.items():
                role = str(role_name or "General").strip() or "General"
                role_names.add(role)
                role_mention_totals[role] += _to_float(role_count)
            for role in role_names:
                role_counts[role] += 1
        else:
            role_counts["General"] += 1
            role_mention_totals["General"] += _to_float(payload.get("total_count"))

    total_role_mentions = sum(role_mention_totals.values())

    roles = sorted(
        (
            {
                "name": role_name,
                "frequency": frequency,
                "mention_count": role_mention_totals.get(role_name, 0.0),
                "mention_count_display": format_count(role_mention_totals.get(role_name, 0.0)),
                "probability": (
                    (role_mention_totals.get(role_name, 0.0) / total_role_mentions)
                    if total_role_mentions > 0
                    else 0.0
                ),
                "probability_display": (
                    f"{((role_mention_totals.get(role_name, 0.0) / total_role_mentions) * 100):.2f}%"
                    if total_role_mentions > 0
                    else "0.00%"
                ),
            }
            for role_name, frequency in role_counts.items()
        ),
        key=lambda item: (-item["mention_count"], -item["frequency"], item["name"]),
    )

    difficulties = sorted(
        (
            {
                "slug": slug,
                "name": DIFFICULTY_LABELS.get(slug, slug.title()),
                "frequency": frequency,
            }
            for slug, frequency in difficulty_counts.items()
        ),
        key=lambda item: (
            DIFFICULTY_ORDER.index(item["slug"])
            if item["slug"] in DIFFICULTY_ORDER
            else len(DIFFICULTY_ORDER),
            item["name"],
        ),
    )

    return {
        "categories": categories,
        "themes": themes,
        "roles": roles,
        "difficulties": difficulties,
    }


def build_prepared_topic_dataset(data: dict[str, Any]) -> dict[str, Any]:
    grouped_themes = build_grouped_theme_view(data)
    filter_metadata = build_filter_metadata(data)
    theme_lookup = {
        theme["theme_slug"]: {
            "section_slug": section["section_slug"],
            "section_name": section["section_name"],
            "theme": theme,
        }
        for section in grouped_themes
        for theme in section.get("themes", [])
    }
    return {
        "overview": build_dsa_overview(data),
        "grouped_themes": grouped_themes,
        "filter_metadata": filter_metadata,
        "theme_lookup": theme_lookup,
    }


PREP_HUB_RAW_REGISTRY: dict[str, dict[str, Any]] = {
    "tcs": {
        "name": "TCS",
        "topic_blocks": list(PREP_HUB_TOPICS.keys()),
        "topics": {
            "dsa-questions": TCS_DSA_DATA,
        },
    }
}


def _build_prepared_registry(raw_registry: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    prepared: dict[str, dict[str, Any]] = {}
    for company_slug, company_payload in raw_registry.items():
        topics = company_payload.get("topics") or {}
        raw_topic_blocks = company_payload.get("topic_blocks") or list(topics.keys())
        topic_blocks = [
            topic_slug for topic_slug in raw_topic_blocks if topic_slug in PREP_HUB_TOPICS
        ]
        if not topic_blocks:
            topic_blocks = [topic_slug for topic_slug in PREP_HUB_TOPICS if topic_slug in topics]
        prepared_topics = {
            topic_slug: build_prepared_topic_dataset(topic_data or {})
            for topic_slug, topic_data in topics.items()
            if topic_slug in PREP_HUB_TOPICS
        }
        prepared[company_slug] = {
            "name": str(company_payload.get("name") or company_slug.upper()),
            "topic_blocks": topic_blocks,
            "topics": prepared_topics,
        }
    return prepared


PREP_HUB_PREPARED_REGISTRY = _build_prepared_registry(PREP_HUB_RAW_REGISTRY)


def get_company_catalog() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for company_slug, company_payload in PREP_HUB_PREPARED_REGISTRY.items():
        topic_blocks = company_payload.get("topic_blocks") or list((company_payload.get("topics") or {}).keys())
        items.append(
            {
                "slug": company_slug,
                "name": company_payload.get("name", company_slug.upper()),
                "topic_count": len(topic_blocks),
            }
        )
    return sorted(items, key=lambda item: item["name"])


def get_company_topics(company_slug: str) -> list[dict[str, str]]:
    company_payload = PREP_HUB_PREPARED_REGISTRY.get(company_slug) or {}
    topic_blocks = company_payload.get("topic_blocks") or list((company_payload.get("topics") or {}).keys())
    topic_block_set = set(topic_blocks)
    ordered_topics: list[dict[str, str]] = []
    for topic_slug, topic_name in PREP_HUB_TOPICS.items():
        if topic_slug in topic_block_set:
            ordered_topics.append({"slug": topic_slug, "name": topic_name})
    return ordered_topics


def get_company_name(company_slug: str) -> str | None:
    company_payload = PREP_HUB_PREPARED_REGISTRY.get(company_slug)
    if not company_payload:
        return None
    return str(company_payload.get("name") or "").strip() or None


def get_topic_name(topic_slug: str) -> str | None:
    return PREP_HUB_TOPICS.get(topic_slug)


def get_prepared_topic_dataset(company_slug: str, topic_slug: str) -> dict[str, Any] | None:
    company_payload = PREP_HUB_PREPARED_REGISTRY.get(company_slug) or {}
    topics = company_payload.get("topics") or {}
    return topics.get(topic_slug)
