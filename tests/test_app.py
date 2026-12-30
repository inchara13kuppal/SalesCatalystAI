"""Offline tests: no real database, API key or model calls."""
import os
import sys

import mongomock
import pymongo

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.update(MONGO_URI="mongodb://test", GEMINI_API_KEY="test", ADMIN_TOKEN="secret")
fake = mongomock.MongoClient()
pymongo.MongoClient = lambda *args, **kwargs: fake

import agent  # noqa: E402
import evals  # noqa: E402
import server  # noqa: E402

db = fake.salescatalyst
client = server.app.test_client()


def setup_function():
    db.crm_leads.delete_many({})
    db.crm_leads.insert_one({"lead_id": "A", "company": "Acme", "title": "IT Director",
                             "draft_status": "Not Started", "status": "Cold"})


def test_agent_and_approval_need_the_owner_token():
    assert client.post("/api/run-agent").status_code == 401
    assert client.post("/api/approve/A", json={}).status_code == 401
    assert client.post("/api/run-agent", headers={"X-Admin-Token": "wrong"}).status_code == 401


def test_leads_without_a_company_are_hidden():
    db.crm_leads.insert_one({"lead_id": "B", "company": "Unknown"})
    body = client.get("/api/leads").get_json()
    assert [lead["lead_id"] for lead in body["data"]] == ["A"]
    assert body["hidden_missing_company"] == ["B"]


def test_rule_checks_catch_leaks_and_placeholders():
    assert evals.rule_check("Hi Unknown, see PROD-001")
    assert not evals.rule_check("Hi there, our Enterprise tier is $50k/yr.")


def test_draft_is_never_passed_when_the_judge_fails(monkeypatch):
    def broken(*args):
        raise RuntimeError("model offline")
    monkeypatch.setattr(evals, "judge_factuality", broken)
    result = evals.evaluate_draft("Hi there, shall we talk?", "context")
    assert result["passed"] is False and result["factuality"] == "not evaluated"


def test_rejected_draft_is_sent_back_for_a_rewrite(monkeypatch):
    monkeypatch.setattr(evals, "judge_factuality", lambda *args: (False, "invented claim"))
    agent._rejections.clear()
    assert agent.save_draft_for_review("A", "Hi there").startswith("Rejected")
