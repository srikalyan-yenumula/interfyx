def test_prep_hub_page_renders(client):
    response = client.get("/prep-hub")
    assert response.status_code == 200
    assert "Prep Hub" in response.text


def test_prep_hub_tcs_dsa_topic_page_renders_filters_and_initial_payload(client):
    response = client.get("/prep-hub/tcs/dsa-questions")
    assert response.status_code == 200
    assert "TCS" in response.text
    assert "DSA Questions" in response.text
    assert "Themes" in response.text
    assert "Show all questions sorted by weight" in response.text
    assert "Difficulty" in response.text
    assert "Load More Themes" in response.text
    assert "initial-theme-page-json" in response.text
    assert "section_slug" in response.text
    assert "dominant" in response.text


def test_prep_hub_tcs_hr_topic_shows_coming_soon(client):
    response = client.get("/prep-hub/tcs/hr-questions")
    assert response.status_code == 200
    assert "HR Questions" in response.text
    assert "coming soon" in response.text.lower()
    assert "Longest Common Subsequence" not in response.text


def test_prep_hub_tcs_dbms_topic_shows_coming_soon(client):
    response = client.get("/prep-hub/tcs/dbms")
    assert response.status_code == 200
    assert "DBMS" in response.text
    assert "coming soon" in response.text.lower()


def test_prep_hub_unknown_company_returns_404(client):
    response = client.get("/prep-hub/unknown/dsa-questions")
    assert response.status_code == 404


def test_prep_hub_unknown_topic_returns_404(client):
    response = client.get("/prep-hub/tcs/unknown-topic")
    assert response.status_code == 404


def test_prep_hub_filter_query_params_route_renders(client):
    response = client.get(
        "/prep-hub/tcs/dsa-questions?category=dominant&themes=Dynamic%20Programming&difficulty=medium"
    )
    assert response.status_code == 200
    assert "category" in response.text
    assert "dominant" in response.text
