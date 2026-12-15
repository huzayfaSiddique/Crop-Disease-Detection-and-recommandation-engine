import json

import pytest
import torch
from fastapi.testclient import TestClient

from backend.app import config
from backend.app.main import app
from backend.app.services import model_service


@pytest.fixture
def client(monkeypatch):
    """Use the reference decision code with controlled scores, without weights."""
    labels = json.loads((config.MODEL_DIR / "class_names.json").read_text())
    settings = json.loads((config.MODEL_DIR / "preprocessing_config.json").read_text())
    scores = torch.zeros(1, 16)

    def bundle(directory):
        return lambda x: scores, labels, settings, lambda img: torch.zeros(3, 224, 224)

    monkeypatch.setattr(model_service, "load_bundle", bundle)
    with TestClient(app) as session:
        session.scores = scores
        yield session
