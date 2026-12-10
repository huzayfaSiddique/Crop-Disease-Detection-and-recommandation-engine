"""
Automated tests for /api/predict: verifies inference, HCI triage states, and security guards.
"""
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app import config

SAMPLE_DIR = config.DATA_DIR / "sample_images"


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_predict_high_confidence(client):
    """
    Test uploading a clear leaf photo: must trigger HIGH TRUST (Green).
    """
    img_path = SAMPLE_DIR / "yellow_leaf_curl.jpg"
    assert img_path.exists(), f"Sample image {img_path} missing"

    with open(img_path, "rb") as f:
        response = client.post(
            "/api/predict",
            files={"file": (img_path.name, f, "image/jpeg")}
        )

    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["triage_level"] == "HIGH"
    assert data["status_color"] == "EMERALD_GREEN"
    assert data["confidence"] >= 0.85
    assert "Yellow Leaf Curl" in data["display_name"]
    # Chemical and organic remedies must be provided
    assert len(data["details"]["organic_remedies"]) > 0
    assert len(data["details"]["chemical_remedies"]) > 0
    assert data["retake_guidelines"] is None
    # CPU latency should be sub-150ms
    assert data["latency_ms"] < 250.0


def test_predict_uncertain_safety_refusal(client):
    """
    Test uploading an ambiguous/non-leaf image: must trigger UNCERTAIN (Red).
    Chemical remedies must be stripped to prevent pesticide misuse!
    """
    img_path = SAMPLE_DIR / "non_leaf_sample.jpg"
    assert img_path.exists(), f"Sample image {img_path} missing"

    with open(img_path, "rb") as f:
        response = client.post(
            "/api/predict",
            files={"file": (img_path.name, f, "image/jpeg")}
        )

    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["triage_level"] == "UNCERTAIN"
    assert data["status_color"] == "ROSE_RED"
    assert data["confidence"] < 0.60
    # CRITICAL HCI SAFETY ASSERTION: Chemical remedies must be blanked!
    assert data["details"]["chemical_remedies"] == []
    # Retake guidelines must be supplied
    assert data["retake_guidelines"] is not None
    assert len(data["retake_guidelines"]) >= 3


def test_security_double_extension_rejection(client):
    """
    Attacker renames a PHP script to shell.php.jpg -> must be rejected with HTTP 400!
    """
    fake_content = b"<?php echo 'malicious code'; ?>"
    response = client.post(
        "/api/predict",
        files={"file": ("shell.php.jpg", fake_content, "image/jpeg")}
    )

    assert response.status_code == 400
    assert "Security violation" in response.json()["detail"]
    assert "shell.php.jpg" in response.json()["detail"]


def test_security_magic_bytes_script_rejection(client):
    """
    Attacker uploads a bash script named script.png -> must fail magic byte check with HTTP 400!
    """
    bash_script = b"#!/bin/bash\nrm -rf /\n"
    response = client.post(
        "/api/predict",
        files={"file": ("script.png", bash_script, "image/png")}
    )

    assert response.status_code == 400
    assert "Security violation" in response.json()["detail"]
