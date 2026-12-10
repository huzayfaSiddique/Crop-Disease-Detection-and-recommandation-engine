"""
Singleton model loading and inference service using optimized TorchScript.
"""
import time
import json
from pathlib import Path
from typing import List, Tuple, Dict, Any
import torch
import torch.nn.functional as F

from backend.app import config


class ModelService:
    _instance = None

    def __init__(self):
        self.model = None
        self.classes: List[str] = []
        self.disease_info: Dict[str, Any] = {}
        self.device = torch.device("cpu")
        self.model_name = "MobileNetV3-Small"
        self.is_loaded = False
        self.start_time = time.time()

    @classmethod
    def get_instance(cls) -> "ModelService":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def load(self) -> None:
        """
        Loads the compiled TorchScript model and metadata into memory.
        """
        if self.is_loaded:
            return

        print("⚡ Loading CropTriage Model into memory...")
        # 1. Load class list
        if not config.CLASSES_PATH.exists():
            raise FileNotFoundError(f"Classes file not found at: {config.CLASSES_PATH}")
        with open(config.CLASSES_PATH, "r") as f:
            self.classes = json.load(f)

        # 2. Load agronomic knowledge base
        if not config.DISEASE_INFO_PATH.exists():
            raise FileNotFoundError(f"Disease metadata not found at: {config.DISEASE_INFO_PATH}")
        with open(config.DISEASE_INFO_PATH, "r") as f:
            self.disease_info = json.load(f)

        # 3. Load TorchScript model (fastest inference, zero dependency on model definition code)
        if config.MODEL_SCRIPTED_PATH.exists():
            self.model = torch.jit.load(str(config.MODEL_SCRIPTED_PATH), map_location=self.device)
            self.model_name = "MobileNetV3 (TorchScript Compiled)"
            print(f"✅ Loaded TorchScript model: {config.MODEL_SCRIPTED_PATH.name}")
        elif config.MODEL_STATE_PATH.exists():
            # Fallback to standard PyTorch state dict (auto-detects small vs large)
            from ml.model import load_inference_model
            self.model = load_inference_model(
                num_classes=len(self.classes),
                weights_path=config.MODEL_STATE_PATH,
                device=str(self.device),
            )
            self.model_name = "MobileNetV3 (PyTorch StateDict)"
            print(f"✅ Loaded state_dict model: {config.MODEL_STATE_PATH.name}")
        else:
            raise FileNotFoundError(f"No model weights found in {config.WEIGHTS_DIR}")

        self.model.eval()
        self.is_loaded = True

        # Warm-up pass with a dummy tensor
        dummy = torch.randn(1, 3, *config.IMAGE_SIZE)
        with torch.no_grad():
            _ = self.model(dummy)
        print("🚀 Model warm-up complete. Ready for sub-30ms requests!")

    def predict(self, tensor: torch.Tensor, top_k: int = 3) -> Tuple[float, List[Tuple[str, float]]]:
        """
        Executes thread-safe inference on preprocessed tensor [1, 3, 224, 224].
        Returns (latency_ms, [(class_name, confidence_float), ...])
        """
        if not self.is_loaded or self.model is None:
            self.load()

        t0 = time.perf_counter()
        with torch.no_grad():
            logits = self.model(tensor)
            probs = F.softmax(logits, dim=1)[0]
        latency_ms = (time.perf_counter() - t0) * 1000

        top_vals, top_indices = torch.topk(probs, min(top_k, len(self.classes)))

        results = []
        for val, idx in zip(top_vals, top_indices):
            class_name = self.classes[idx.item()]
            results.append((class_name, float(val.item())))

        return latency_ms, results
