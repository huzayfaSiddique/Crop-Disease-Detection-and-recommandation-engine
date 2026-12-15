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


def test_catalogue_and_education_profiles(client):
    items = client.get("/api/diseases").json()
    assert len(items) == 10
    assert {item["crop"] for item in items} == {"Chilli", "Citrus", "Potato", "Tomato", "Wheat"}
    for item in items:
        detail = client.get("/api/diseases/" + item["class_name"])
        assert detail.status_code == 200
        body = detail.json()
        assert body["symptoms"] and body["prevention"]
    for name in ["Out_of_Scope___Non_Leaf_or_Unsupported", "unknown"]:
        assert client.get("/api/diseases/" + name).status_code == 404
