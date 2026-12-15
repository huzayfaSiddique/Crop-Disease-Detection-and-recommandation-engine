import math
from io import BytesIO

import pytest
from PIL import Image

from backend.app import config

PHOTO = (config.PROJECT_ROOT / "ml/data/sample_images/septoria_leaf_spot.jpg").read_bytes()


@pytest.mark.parametrize("index,confidence,level", [
    (12, 0.79999, "UNCERTAIN"),  # reference rounds this to 0.8 after deciding
    (12, 0.80, "MODERATE"),
    (12, 0.93, "HIGH"),
    (6, 0.999, "UNCERTAIN"),
])
def test_reference_decision(client, index, confidence, level):
    client.scores.fill_(-100)
    client.scores[0, 0] = 0
    client.scores[0, index] = math.log(confidence / (1 - confidence))
    response = client.post("/api/predict", files={"file": ("leaf.jpg", PHOTO, "image/jpeg")})
    assert response.status_code == 200
    result = response.json()
    assert result["triage_level"] == level
    assert result["confidence"] == round(confidence, 4)
    if level == "UNCERTAIN":
        assert result["retake_guidelines"]
        assert not result["details"]["symptoms"]
        assert not result["details"]["chemical_remedies"]
        assert result["details"]["crop"] == "Unknown"
    else:
        assert result["details"]["symptoms"]
        assert result["retake_guidelines"] is None


@pytest.mark.parametrize("name,data,mime,status", [
    ("leaf.jpg", b"", "image/jpeg", 400),
    ("leaf.php.jpg", PHOTO, "image/jpeg", 400),
    ("leaf.jpg", b"#!/bin/bash\ninvalid", "image/jpeg", 400),
    ("leaf.jpg", PHOTO[:30], "image/jpeg", 400),
    ("leaf.jpg", PHOTO, "image/png", 415),
    ("leaf.png", PHOTO, "image/jpeg", 415),
    ("leaf.jpg", bytes(config.MAX_FILE_SIZE_BYTES + 1), "image/jpeg", 413),
])
def test_bad_upload(client, name, data, mime, status):
    response = client.post("/api/predict", files={"file": (name, data, mime)})
    assert response.status_code == status
    assert response.json()["detail"]


def test_one_file_only(client):
    field = ("file", ("leaf.jpg", PHOTO, "image/jpeg"))
    for files in [[], [field, field], [("other", field[1])]]:
        assert client.post("/api/predict", files=files).status_code == 422


@pytest.mark.parametrize("alpha_only", [False, True])
def test_uniform_model_input_is_rejected(client, alpha_only):
    photo = Image.new("RGBA", (64, 64), (0, 0, 0, 0 if alpha_only else 255))
    if alpha_only:
        photo.paste((0, 0, 0, 255), (4, 2, 20, 30))
    stream = BytesIO()
    photo.save(stream, "PNG")
    result = client.post("/api/predict", files={"file": ("flat.png", stream.getvalue(), "image/png")})
    assert result.status_code == 422
    assert result.json()["detail"]["code"] == "flat_image"
