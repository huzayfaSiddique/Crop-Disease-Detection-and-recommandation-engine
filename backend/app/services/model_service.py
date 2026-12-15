"""One CPU bundle per FastAPI lifespan. Never reload on a scan."""
import json
import logging
import time
from io import BytesIO

import torch
from dataset_pipeline.scripts.predict_five_crops import load_bundle, predict_image
from backend.app import config

log = logging.getLogger(__name__)


class ModelService:
    def __init__(self):
        self.started = time.monotonic()
        self.classes = []
        self.profiles = {}
        self.model = None

    def load(self):
        try:
            directory = config.MODEL_DIR
            model, labels, settings, transform = load_bundle(directory)
            indices = json.loads((directory / "class_to_index.json").read_text(encoding="utf-8"))
            if len(labels) != 16 or indices != dict(zip(labels, range(16))):
                raise ValueError("Inconsistent v2 label order")
            self.threshold = float(settings["rejection_threshold"])
            if self.threshold != 0.80 or not settings["pad_to_square"]:
                raise ValueError("Unexpected v2 preprocessing or rejection rules")
            size = settings["image_size"]
            with torch.no_grad():
                output = model(torch.zeros(1, 3, size, size))
            if output.shape != (1, len(labels)) or not torch.isfinite(output).all():
                raise ValueError("Unexpected v2 output")
        except Exception:
            log.exception("Cannot initialize v2 model at %s", config.MODEL_DIR)
            return

        self.model, self.classes, self.transform = model, labels, transform
        # Match by class label and allow casing differences in profile keys.
        try:
            source = json.loads(config.DISEASE_INFO_PATH.read_text(encoding="utf-8"))
            by_name = {name.casefold(): info for name, info in source.items()}
            self.profiles = {name: by_name[name.casefold()] for name in labels
                             if name.casefold() in by_name}
        except (OSError, ValueError, AttributeError):
            log.exception("Educational profiles unavailable")

    def predict(self, image: BytesIO, *, focus: bool = False):
        # Pillow accepts a named stream in place of a path. Keep the original
        # bytes and EXIF for the team's predictor; no temporary photo on disk.
        return predict_image(image, self.model, self.classes, self.transform, self.threshold, focus=focus)
