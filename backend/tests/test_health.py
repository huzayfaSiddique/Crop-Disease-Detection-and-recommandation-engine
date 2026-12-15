from fastapi.testclient import TestClient

from backend.app import config
from backend.app.main import app


def test_missing_weights(monkeypatch, tmp_path):
    for filename in ("class_names.json", "preprocessing_config.json", "class_to_index.json"):
        (tmp_path / filename).write_bytes((config.MODEL_DIR / filename).read_bytes())
    monkeypatch.setattr(config, "MODEL_DIR", tmp_path)
    with TestClient(app) as client:
        health = client.get("/api/health").json()
        assert health["status"] == "UNAVAILABLE"
        assert not health["model_loaded"]
        assert health["supported_classes"] == []
        assert client.post("/api/predict", files={"file": ("leaf.jpg", b"x")}).status_code == 503


def test_catalogue_and_missing_education(client):
    items = client.get("/api/diseases").json()
    assert len(items) == 10
    assert {item["crop"] for item in items} == {"Chilli", "Citrus", "Potato", "Tomato", "Wheat"}
    assert client.get("/api/diseases/Tomato___Septoria_Leaf_Spot").json()["symptoms"]
    for name in ["Tomato___Leaf_Blight", "Wheat___Brown_Rust", "unknown"]:
        assert client.get("/api/diseases/" + name).status_code == 404
