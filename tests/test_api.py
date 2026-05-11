import json
from pathlib import Path

from fastapi.testclient import TestClient


def test_health(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_parse_idea_updates_memory_and_returns_questions(client: TestClient) -> None:
    response = client.post(
        "/api/idea/parse",
        json={"user_id": "u1", "idea_text": "landing page + 3D motion, React and Three.js, tech style"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["parsed_intent"]["target_scene"] == "indie_site"
    assert "Three.js" in body["parsed_intent"]["skills"]
    assert "tech" in body["parsed_intent"]["styles"]


def test_rejects_invalid_user_id(client: TestClient) -> None:
    response = client.post(
        "/api/idea/parse",
        json={"user_id": "../bad user", "idea_text": "React landing page"},
    )

    assert response.status_code == 422


def test_rejects_overlong_user_id(client: TestClient) -> None:
    response = client.post(
        "/api/recommend",
        json={"user_id": "u" * 101, "parsed_intent": {}, "top_n": 5},
    )

    assert response.status_code == 422


def test_recommend_returns_empty_list_when_no_cases(client: TestClient) -> None:
    response = client.post(
        "/api/recommend",
        json={"user_id": "u1", "parsed_intent": {"skills": ["React"]}, "top_n": 5},
    )

    assert response.status_code == 200
    assert response.json() == []


def test_upload_recommend_and_feedback_loop(client: TestClient) -> None:
    upload_response = client.post(
        "/api/case/upload",
        json={
            "user_id": "u1",
            "title": "Apple Style 3D Landing Page",
            "url": "https://example.com/apple-3d",
            "source": "Behance",
            "skills": ["React", "Three.js"],
            "summary": "### Highlights\n\nMinimal product showcase with 3D motion.",
            "media": ["https://example.com/demo.gif"],
            "metadata": {"style": "tech", "type": "indie_site", "features": ["3d_motion"]},
        },
    )
    assert upload_response.status_code == 200
    case_id = upload_response.json()["case_id"]

    recommend_response = client.post(
        "/api/recommend",
        json={
            "user_id": "u1",
            "parsed_intent": {
                "target_scene": "indie_site",
                "features": ["3d_motion"],
                "styles": ["tech"],
                "skills": ["React", "Three.js"],
            },
            "top_n": 5,
        },
    )
    assert recommend_response.status_code == 200
    recommendations = recommend_response.json()
    assert recommendations[0]["case_id"] == case_id
    assert recommendations[0]["match_score"] >= 80

    feedback_response = client.post(
        "/api/feedback",
        json={"user_id": "u1", "case_id": case_id, "score": 95, "remark": "Good style fit"},
    )
    assert feedback_response.status_code == 200
    assert feedback_response.json() == {"status": "ok"}


def test_ai_query_uses_local_adapter_without_api_key(client: TestClient) -> None:
    response = client.post(
        "/api/ai/query",
        json={"user_id": "u1", "input": "React Three.js landing page 3D motion"},
    )

    assert response.status_code == 200
    body = response.json()
    assert "React" in body["skills"]
    assert body["summary_markdown"].startswith("### Recommendation Direction")


def test_ai_query_event_does_not_store_sensitive_fields(client: TestClient, db_path: Path) -> None:
    response = client.post(
        "/api/ai/query",
        json={
            "user_id": "u1",
            "input": "React landing page",
            "api_key": "sk-secret",
            "api_url": "https://sensitive.example/v1/chat/completions",
        },
    )
    assert response.status_code == 200

    import sqlite3

    connection = sqlite3.connect(db_path)
    row = connection.execute(
        "SELECT payload FROM events WHERE event_type = 'ai_call' ORDER BY created_at DESC LIMIT 1"
    ).fetchone()

    payload = json.loads(row[0])
    assert "api_key" not in payload
    assert "api_url" not in payload
    assert "sk-secret" not in row[0]


def test_database_errors_are_sanitized(client: TestClient) -> None:
    response = client.post(
        "/api/feedback",
        json={"user_id": "u1", "case_id": "missing_case", "score": 80},
    )

    assert response.status_code == 500
    assert response.json() == {"status": "error", "detail": "Database error"}
