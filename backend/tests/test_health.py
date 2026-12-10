"""
Automated tests for health and disease catalog endpoints.
"""
import pytest
from fastapi.testclient import TestClient
from backend.app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_health_check(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ONLINE"
    assert data["model_loaded"] is True
    assert data["num_classes"] == 10
    assert "Tomato___healthy" in data["supported_classes"]


def test_list_diseases(client):
    response = client.get("/api/diseases")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 10
    assert any(d["class_name"] == "Tomato___healthy" for d in data)


def test_get_single_disease(client):
    response = client.get("/api/diseases/Tomato___healthy")
    assert response.status_code == 200
    data = response.json()
    assert data["display_name"] == "Healthy Tomato Leaf"
    assert len(data["symptoms"]) > 0


def test_get_nonexistent_disease(client):
    response = client.get("/api/diseases/NonExistent_Disease")
    assert response.status_code == 404
