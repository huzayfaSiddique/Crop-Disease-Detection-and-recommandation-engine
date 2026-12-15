"""Real v2 bundle parity, independent of the controlled-score fixtures."""
import json
import mimetypes

from fastapi.testclient import TestClient
from PIL import Image

from backend.app import config
from backend.app.main import app
from dataset_pipeline.scripts.predict_five_crops import load_bundle, predict_image


def test_live_bundle_matches_reference(tmp_path):
    model, labels, settings, transform = load_bundle(config.MODEL_DIR)
    indices = json.loads((config.MODEL_DIR / "class_to_index.json").read_text())
    assert labels == sorted(indices, key=indices.get)
    assert len(labels) == 16 and settings["rejection_threshold"] == 0.8
    samples = config.PROJECT_ROOT / "dataset_pipeline/data/internet_stress_test_20"
    pilot = config.PROJECT_ROOT / "ml/data/sample_images"
    rotated = tmp_path / "portrait.jpg"
    with Image.open(samples / "13_chilli_leaf.jpg") as photo:
        exif = Image.Exif()
        exif[274] = 6
        photo.resize((301, 200)).save(rotated, exif=exif)
    with TestClient(app) as client:
        health = client.get("/api/health").json()
        assert health["model_loaded"] and health["status"] == "ONLINE"
        assert health["supported_classes"] == labels
        photos = [*sorted(samples.glob("*.jpg")), *sorted(pilot.glob("*.jpg")),
                  pilot / "image.png", rotated]
        for image in photos:
            ref = predict_image(image, model, labels, transform, settings["rejection_threshold"])
            response = client.post("/api/predict", files={
                "file": (image.name, image.read_bytes(), mimetypes.guess_type(image)[0])
            })
            assert response.status_code == 200, image.name
            result = response.json()
            assert result["predicted_class"] == ref["raw_top1_class"], image.name
            assert result["confidence"] == ref["confidence"], image.name
            accepted = result["triage_level"] != "UNCERTAIN"
            assert accepted == (ref["status"] == "ACCEPTED"), image.name
            assert [(p["class_name"], p["confidence"]) for p in result["top3_predictions"]] == [
                (p["class_name"], p["confidence"]) for p in ref["top_k"]
            ], image.name


def test_closer_view_requires_crop_and_rechecks_a_real_rejected_leaf():
    samples = config.PROJECT_ROOT / "dataset_pipeline/data/internet_stress_test_20"

    with TestClient(app) as client:
        def scan(name, query=""):
            photo = samples / name
            response = client.post("/api/predict" + query, files={
                "file": (photo.name, photo.read_bytes(), "image/jpeg")
            })
            assert response.status_code == 200, response.text
            return response.json()

        leaf = "01_tomato_septoria_leaf.jpg"
        full = scan(leaf)
        assert full["decision_reason"] == "out_of_scope"

        focus = scan(leaf, "?crop=Tomato&view=center")
        assert focus["analysis_view"] == "center" and focus["decision_reason"] is None
        assert focus["predicted_class"] == "Tomato___Septoria_Leaf_Spot"
        assert focus["confidence"] >= 0.8

        mismatch = scan("13_chilli_leaf.jpg", "?crop=Chilli")
        assert mismatch["decision_reason"] == "crop_mismatch"
        assert mismatch["triage_level"] == "UNCERTAIN"
        assert not mismatch["details"]["symptoms"]

        dog = scan("19_ood_golden_retriever.jpg", "?crop=Tomato&view=center")
        assert dog["decision_reason"] == "views_disagree"
        assert dog["triage_level"] == "UNCERTAIN"
        assert scan("20_ood_hotdog.jpg", "?crop=Tomato&view=center")["decision_reason"] == "out_of_scope"

        response = client.post("/api/predict?view=center", files={
            "file": (leaf, (samples / leaf).read_bytes(), "image/jpeg")
        })
        assert response.status_code == 422
