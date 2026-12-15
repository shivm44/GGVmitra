"""
Tests for Flask Endpoints, Reporting Subsystem, and Session Isolation.
"""

import json
import pytest
from app import app


@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client


def test_home_page(client):
    res = client.get("/")
    assert res.status_code == 200
    assert b"GGV AI Helpdesk" in res.data
    assert b"NAAC A++" in res.data
    assert b"Visitors:" in res.data
    assert b"Verified Sources:" not in res.data


def test_health_endpoint(client):
    res = client.get("/health")
    assert res.status_code == 200
    data = res.get_json()
    assert data["status"] == "healthy"
    assert data["departments_count"] == 33
    assert data["rag_chunks_indexed"] >= 200
    assert "visitor_count" in data


def test_departments_endpoint(client):
    res = client.get("/departments")
    assert res.status_code == 200
    data = res.get_json()
    assert data["total_departments"] == 33
    dept_ids = [d["department_id"] for d in data["departments"]]
    assert "csit" in dept_ids
    assert "mathematics" in dept_ids
    assert "law" in dept_ids
    assert "pharmacy" in dept_ids


def test_chat_endpoint_grounded(client):
    res = client.post(
        "/chat",
        json={"message": "Who is the head of the CSIT Department?", "language": "en"}
    )
    assert res.status_code == 200
    data = res.get_json()
    assert "Pushplata" in data["response"] or "HoD" in data["response"]
    assert "citations" not in data
    assert data["moderated"] is False


def test_chat_endpoint_moderated(client):
    res = client.post(
        "/chat",
        json={"message": "You motherfucker answer me now"}
    )
    assert res.status_code == 200
    data = res.get_json()
    assert data["moderated"] is True
    assert "Unacceptable Language" in data["response"]


def test_visitor_count_endpoint_deduplication(client):
    # First request in session -> is_new_session True
    res1 = client.get("/visitor-count")
    assert res1.status_code == 200
    data1 = res1.get_json()
    assert data1["is_new_session"] is True
    c1 = data1["count"]

    # Second request in same session -> is_new_session False, same count
    res2 = client.get("/visitor-count")
    assert res2.status_code == 200
    data2 = res2.get_json()
    assert data2["is_new_session"] is False
    assert data2["count"] == c1


def test_submit_report_and_fetch(client):
    payload = {
        "category": "incorrect_university_info",
        "response_text": "Sample wrong answer snippet",
        "user_query": "What is the fee for MCA?",
        "explanation": "Fee mentioned was slightly off."
    }
    res = client.post("/report", json=payload)
    assert res.status_code == 200
    data = res.get_json()
    assert data["status"] == "success"
    assert "report_id" in data

    # Verify report is logged
    rep_res = client.get("/reports")
    assert rep_res.status_code == 200
    rep_data = rep_res.get_json()
    assert rep_data["total_reports"] >= 1


def test_session_reset(client):
    res = client.post("/reset")
    assert res.status_code == 200
    data = res.get_json()
    assert "reset successfully" in data["status"]


def test_chat_course_followup_session(client):
    r1 = client.post("/chat", json={"message": "Tell me about BCA", "language": "en"})
    assert r1.status_code == 200
    d1 = r1.get_json()
    assert "citations" not in d1
    assert "BCA" in (d1.get("programme") or "") or "BCA" in d1["response"]

    r2 = client.post("/chat", json={"message": "What is its fee?", "language": "en"})
    assert r2.status_code == 200
    d2 = r2.get_json()
    assert "citations" not in d2
    assert "BCA" in (d2.get("programme") or "") or "BCA" in d2["response"]


def test_llm_client_config_thought_filtering_and_error_logging(monkeypatch, caplog):
    from unittest.mock import MagicMock
    from core.llm.client import LLMClient, DEFAULT_MODEL

    assert DEFAULT_MODEL == "gemini-3.5-flash"
    client = LLMClient(api_key="test-key")
    assert client.timeout >= 20

    # 1. Thought parts should be skipped in favor of the actual answer part
    ok_resp = MagicMock()
    ok_resp.status_code = 200
    ok_resp.json.return_value = {
        "candidates": [{
            "content": {
                "parts": [
                    {"thought": True, "text": "internal reasoning"},
                    {"text": "Prof. Alok Kumar Chakrawal is the Vice-Chancellor of GGV."}
                ]
            }
        }]
    }
    captured_payload = {}

    def fake_post_ok(url, headers=None, params=None, json=None, timeout=None):
        captured_payload.update(json or {})
        return ok_resp

    monkeypatch.setattr("core.llm.client.requests.post", fake_post_ok)
    ans = client._call_gemini_api("vc", "[1] VC: Prof. Alok Kumar Chakrawal", "en")
    assert ans == "Prof. Alok Kumar Chakrawal is the Vice-Chancellor of GGV."
    assert captured_payload["generationConfig"]["maxOutputTokens"] >= 2048

    # 2. Non-200 HTTP errors must be logged explicitly (never silently dropped)
    err_resp = MagicMock()
    err_resp.status_code = 404
    err_resp.text = '{"error": {"message": "Model not found"}}'
    monkeypatch.setattr("core.llm.client.requests.post", lambda *a, **kw: err_resp)

    with caplog.at_level("ERROR"):
        res = client._call_gemini_api("vc", "[1] VC: Prof. Alok Kumar Chakrawal", "en")
    assert res is None
    assert "404" in caplog.text
