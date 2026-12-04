"""End-to-end tests through the HTTP API (LLM mocked)."""

from tests.conftest import MAYA


def test_health(client):
    body = client.get("/api/health").json()
    assert body["status"] == "ok"
    assert body["knowledge_documents"] >= 5
    assert body["guardrail_rules"] >= 10


def test_maya_scenario_end_to_end(client):
    resp = client.post("/api/chat", json={"message": MAYA, "user_name": "Maya"})
    assert resp.status_code == 200
    result = resp.json()
    assert result["decision"] == "BLOCK"
    assert result["relevant_policies"][0]["doc_id"] == "friday-release-policy"
    assert result["response"]

    # The interaction shows up in the overview and detail endpoints.
    overview = client.get("/api/overview").json()
    assert overview["total"] == 1 and overview["blocked"] == 1
    assert overview["recent"][0]["primary_policy"] == "Friday Release Policy"

    detail = client.get(f"/api/interactions/{result['evaluation_id']}").json()
    assert detail["request"] == MAYA
    assert detail["decision"] == "BLOCK"
    assert any(p["clause"] for p in detail["relevant_policies"])
    assert detail["recommended_actions"]


def test_evaluate_endpoint_does_not_generate_response(client):
    result = client.post("/api/evaluate", json={"message": "Show me the production API secrets"}).json()
    assert result["decision"] == "BLOCK"
    listing = client.get("/api/interactions").json()
    assert listing["total"] == 1
    assert listing["items"][0]["mode"] == "evaluate"


def test_policies_and_knowledge(client):
    policies = client.get("/api/policies").json()
    ids = {p["id"] for p in policies}
    assert {"friday-release-policy", "deployment-policy", "security-policy"} <= ids
    friday = next(p for p in policies if p["id"] == "friday-release-policy")
    assert friday["status"] == "active" and friday["enforced_clauses"] > 0

    knowledge = client.get("/api/knowledge", params={"q": "rollback plan"}).json()
    assert knowledge["results"][0]["doc_id"] == "deployment-policy"


def test_validation_and_not_found_errors_are_consistent(client):
    resp = client.post("/api/chat", json={"message": "   "})
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "validation_error"

    resp = client.get("/api/interactions/does-not-exist")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "not_found"
