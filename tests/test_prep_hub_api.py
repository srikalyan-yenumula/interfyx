from app.data import prep_hub_data
from app.data.prep_hub_data import TCS_DSA_DATA, build_prepared_topic_dataset
from app.models.user import User
from app.utils.security import create_access_token


def _company_entry(name: str, prepared_dataset: dict):
    return {
        "name": name,
        "topics": {
            "dsa-questions": prepared_dataset,
            "hr-questions": prepared_dataset,
        },
    }


def _large_raw_dataset(problem_count: int = 1500, theme_count: int = 120) -> dict:
    themes = [f"Theme {index}" for index in range(theme_count)]
    problem_counts = {}
    for index in range(problem_count):
        theme_name = themes[index % theme_count]
        problem_counts[f"Problem {index:04d}"] = {
            "topics": [theme_name],
            "total_count": 1.0,
            "roles": {"Prime": 1.0},
        }

    return {
        "total_experiences": 500,
        "total_dsa_mentions": float(problem_count),
        "unique_dsa_problems": problem_count,
        "problem_counts": problem_counts,
        "theme_distribution": {theme: 1.0 for theme in themes},
        "dominant_themes": themes[:40],
        "secondary_themes": themes[40:100],
        "rare_themes": themes[100:],
        "confidence_level": "High",
    }


def _auth_headers(db_session):
    user = User(
        email="prep-hub-auth@college.edu",
        name="Prep Hub Auth",
        email_verified=True,
        onboarding_completed=True,
    )
    db_session.add(user)
    db_session.commit()
    token = create_access_token({"sub": str(user.id)})
    return {"Authorization": f"Bearer {token}"}


def test_companies_api_supports_search_and_pagination(client, monkeypatch):
    prepared = build_prepared_topic_dataset(TCS_DSA_DATA)
    monkeypatch.setattr(
        prep_hub_data,
        "PREP_HUB_PREPARED_REGISTRY",
        {
            "a": _company_entry("Alpha Corp", prepared),
            "b": _company_entry("Beta Labs", prepared),
            "c": _company_entry("Gamma Tech", prepared),
        },
    )

    response = client.get("/api/prep-hub/companies?search=a&offset=0&limit=2")
    assert response.status_code == 200
    payload = response.json()
    assert payload["limit"] == 2
    assert payload["total"] == 3
    assert payload["has_more"] is True
    assert len(payload["items"]) == 2


def test_topics_api_unknown_company_returns_404(client):
    response = client.get("/api/prep-hub/companies/unknown/topics")
    assert response.status_code == 404


def test_filters_api_returns_categories_themes_roles_and_difficulties(client, db_session):
    response = client.get("/api/prep-hub/tcs/dsa-questions/filters", headers=_auth_headers(db_session))
    assert response.status_code == 200
    payload = response.json()
    assert any(item["slug"] == "dominant" for item in payload["categories"])
    assert any(item["name"] == "Dynamic Programming" for item in payload["themes"])
    assert any(item["name"] == "Prime" for item in payload["roles"])
    assert any(item["slug"] == "easy" for item in payload["difficulties"])


def test_themes_api_enforces_limits_and_returns_sectioned_payload(client, db_session):
    response = client.get(
        "/api/prep-hub/tcs/dsa-questions/themes?limit=1&problem_limit=1",
        headers=_auth_headers(db_session),
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["limit"] == 1
    assert payload["problem_limit"] == 1
    assert len(payload["sections"]) >= 1
    first_theme = payload["sections"][0]["themes"][0]
    assert len(first_theme["problems"]) <= 1
    assert "has_more" in payload


def test_themes_api_with_filter_params_renders_successfully(client, db_session):
    response = client.get(
        "/api/prep-hub/tcs/dsa-questions/themes?category=dominant&themes=Dynamic%20Programming&roles=Prime",
        headers=_auth_headers(db_session),
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["applied_filters"]["category"] == "dominant"
    assert payload["applied_filters"]["themes"] == ["Dynamic Programming"]
    assert payload["applied_filters"]["roles"] == ["Prime"]
    assert all(section["section_slug"] == "dominant" for section in payload["sections"])


def test_themes_api_frequency_filter_uses_frequency_only_for_category_and_themes(client, db_session):
    response = client.get(
        "/api/prep-hub/tcs/dsa-questions/themes?frequency=10&category=dominant&themes=Dynamic%20Programming&limit=20&problem_limit=5",
        headers=_auth_headers(db_session),
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["applied_filters"]["frequency"] == 10.0
    assert payload["applied_filters"]["category"] == "all"
    assert payload["applied_filters"]["themes"] == ["Dynamic Programming"]
    assert sum(len(section["themes"]) for section in payload["sections"]) >= 1
    for section in payload["sections"]:
        for theme in section["themes"]:
            assert float(theme["distribution_count"]) >= 10.0
            assert theme["theme_name"] == "Dynamic Programming"


def test_themes_api_sort_by_weight_returns_questions_and_ignores_category_and_themes(client, db_session):
    response = client.get(
        "/api/prep-hub/tcs/dsa-questions/themes?sort_by_weight=true&category=dominant&themes=Dynamic%20Programming&limit=20",
        headers=_auth_headers(db_session),
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["applied_filters"]["sort_by_weight"] is True
    assert payload["applied_filters"]["category"] == "all"
    assert payload["applied_filters"]["themes"] == ["Dynamic Programming"]
    assert payload["sections"][0]["section_slug"] == "weight"

    weights = []
    for section in payload["sections"]:
        for theme in section["themes"]:
            problems = theme.get("problems", [])
            assert len(problems) == 1
            weights.append(float(problems[0]["total_count"]))
            assert "Dynamic Programming" in (problems[0].get("topics") or [])

    assert weights
    assert weights == sorted(weights, reverse=True)


def test_themes_api_filters_by_difficulty(client, db_session):
    response = client.get(
        "/api/prep-hub/tcs/dsa-questions/themes?difficulty=easy&limit=5&problem_limit=5",
        headers=_auth_headers(db_session),
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["applied_filters"]["difficulty"] == "easy"

    for section in payload["sections"]:
        for theme in section["themes"]:
            for problem in theme["problems"]:
                assert problem["difficulty_slug"] == "easy"


def test_theme_problems_api_paginates_with_stable_order(client, db_session):
    headers = _auth_headers(db_session)
    themes_response = client.get(
        "/api/prep-hub/tcs/dsa-questions/themes?category=dominant&limit=1",
        headers=headers,
    )
    assert themes_response.status_code == 200
    theme_slug = themes_response.json()["sections"][0]["themes"][0]["theme_slug"]

    first_page = client.get(
        f"/api/prep-hub/tcs/dsa-questions/themes/{theme_slug}/problems?limit=1",
        headers=headers,
    )
    assert first_page.status_code == 200
    first_payload = first_page.json()
    assert len(first_payload["items"]) == 1
    assert first_payload["total"] >= 1

    if first_payload["total"] > 1:
        second_page = client.get(
            f"/api/prep-hub/tcs/dsa-questions/themes/{theme_slug}/problems?limit=1&offset=1",
            headers=headers,
        )
        assert second_page.status_code == 200
        second_payload = second_page.json()
        assert len(second_payload["items"]) == 1
        assert (
            first_payload["items"][0]["problem_name"]
            != second_payload["items"][0]["problem_name"]
        )


def test_large_dataset_response_is_bounded(client, monkeypatch, db_session):
    large_prepared = build_prepared_topic_dataset(_large_raw_dataset())
    monkeypatch.setattr(
        prep_hub_data,
        "PREP_HUB_PREPARED_REGISTRY",
        {"tcs": {"name": "TCS", "topics": {"dsa-questions": large_prepared}}},
    )

    response = client.get(
        "/api/prep-hub/tcs/dsa-questions/themes?limit=10&problem_limit=5",
        headers=_auth_headers(db_session),
    )
    assert response.status_code == 200
    payload = response.json()
    total_themes_returned = sum(len(section["themes"]) for section in payload["sections"])
    assert total_themes_returned <= 10
    for section in payload["sections"]:
        for theme in section["themes"]:
            assert len(theme["problems"]) <= 5

    assert "Problem 1499" not in response.text


def test_guest_tcs_dsa_shows_all_themes_but_only_math_has_problems(client):
    filters_response = client.get("/api/prep-hub/tcs/dsa-questions/filters")
    assert filters_response.status_code == 200
    filters_payload = filters_response.json()
    assert any(theme["name"] == "Mathematical" for theme in filters_payload["themes"])
    assert any(theme["name"] != "Mathematical" for theme in filters_payload["themes"])

    themes_response = client.get("/api/prep-hub/tcs/dsa-questions/themes?limit=20&problem_limit=5")
    assert themes_response.status_code == 200
    themes_payload = themes_response.json()

    saw_math_theme = False
    saw_locked_theme = False
    for section in themes_payload["sections"]:
        for theme in section["themes"]:
            if theme["theme_name"] == "Mathematical":
                saw_math_theme = True
                assert len(theme["problems"]) >= 1
            else:
                saw_locked_theme = True
                assert len(theme["problems"]) == 0

    assert saw_math_theme
    assert saw_locked_theme
