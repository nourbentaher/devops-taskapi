from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_task_lifecycle():
    created = client.post("/tasks", json={"title": "Learn DevOps"})
    assert created.status_code == 201
    url = f"/tasks/{created.json()['id']}"
    assert client.get(url).json()["title"] == "Learn DevOps"
    assert len(client.get("/tasks").json()) == 1
    updated = client.put(url, json={"title": "Learn DevOps", "done": True})
    assert updated.json()["done"] is True
    assert client.delete(url).status_code == 204
    assert client.get(url).status_code == 404


def test_validation():
    assert client.post("/tasks", json={"title": ""}).status_code == 422


def test_metrics_and_headers():
    response = client.get("/health")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert len(response.headers["X-Trace-Id"]) == 32
    assert "http_requests_total" in client.get("/metrics").text
