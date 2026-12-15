import json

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
    profiles = json.loads(config.DISEASE_INFO_PATH.read_text(encoding="utf-8"))
    class_names = [item["class_name"] for item in items]
    class_names.extend(f"{crop}___Healthy" for crop in ("Chilli", "Citrus", "Potato", "Tomato", "Wheat"))
    for name in class_names:
        detail = client.get("/api/diseases/" + name)
        assert detail.status_code == 200
        profile = detail.json()
        assert profile["symptoms"] and profile["symptoms"] == profiles[name]["symptoms"]
        assert profile["prevention"] and profile["prevention"] == profiles[name]["prevention"]
        assert not profile["organic_remedies"]
        assert not profile["chemical_remedies"]
    for name in ["Out_of_Scope___Non_Leaf_or_Unsupported", "unknown"]:
        assert client.get("/api/diseases/" + name).status_code == 404
