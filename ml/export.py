"""
Model export and TorchScript compilation for high-speed FastAPI inference.
"""
import json
from pathlib import Path
from PIL import Image
import torch
import torch.nn.functional as F

from ml import config
from ml.model import create_mobilenet_v3
from ml.dataset import get_val_transforms


def export_to_torchscript(weights_path: Path = config.MODEL_SAVE_PATH, output_path: Path = config.SCRIPTED_MODEL_PATH):
    """
    Compiles PyTorch state_dict into a standalone TorchScript file (.pt).
    """
    if not weights_path.exists():
        raise FileNotFoundError(f"Weights file not found at: {weights_path}")

    # Load classes
    with open(config.CLASSES_PATH, "r") as f:
        classes = json.load(f)

    model = create_mobilenet_v3(num_classes=len(classes), pretrained=False)
    model.load_state_dict(torch.load(weights_path, map_location="cpu"))
    model.eval()

    # Trace model with example input
    example_input = torch.randn(1, 3, *config.IMAGE_SIZE)
    traced_model = torch.jit.trace(model, example_input)
    traced_model.save(str(output_path))
    print(f"✅ Successfully compiled & exported TorchScript model to: {output_path}")


def predict_single_image(image_path: str or Path, weights_path: Path = config.MODEL_SAVE_PATH):
    """
    Runs inference on a single image and outputs calibrated HCI confidence levels.
    """
    with open(config.CLASSES_PATH, "r") as f:
        classes = json.load(f)

    with open(config.DISEASE_INFO_PATH, "r") as f:
        disease_info = json.load(f)

    model = create_mobilenet_v3(num_classes=len(classes), pretrained=False)
    model.load_state_dict(torch.load(weights_path, map_location="cpu"))
    model.eval()

    transform = get_val_transforms()
    img = Image.open(image_path).convert("RGB")
    tensor = transform(img).unsqueeze(0)

    with torch.no_grad():
        logits = model(tensor)
        probs = F.softmax(logits, dim=1)[0]
        conf, pred_idx = probs.max(0)
        confidence = conf.item()
        class_name = classes[pred_idx.item()]

    # Calibrate HCI Triage state
    if confidence >= config.HIGH_CONFIDENCE_THRESHOLD:
        triage_level = "HIGH"
        status_color = "EMERALD_GREEN"
        action_message = "High confidence diagnosis. Actionable remedies ready."
    elif confidence >= config.MODERATE_CONFIDENCE_THRESHOLD:
        triage_level = "MODERATE"
        status_color = "AMBER_YELLOW"
        action_message = "Probable diagnosis. Please verify leaf symptoms with the checklist."
    else:
        triage_level = "UNCERTAIN"
        status_color = "ROSE_RED"
        action_message = "Confidence too low for safe diagnosis. Retake photo with good lighting."

    details = disease_info.get(class_name, {})

    return {
        "class_name": class_name,
        "display_name": details.get("display_name", class_name),
        "confidence": round(confidence, 4),
        "triage_level": triage_level,
        "status_color": status_color,
        "message": action_message,
        "details": details
    }


if __name__ == "__main__":
    if config.MODEL_SAVE_PATH.exists():
        export_to_torchscript()
    else:
        print(f"Model weights not found at {config.MODEL_SAVE_PATH}. Train model first.")
