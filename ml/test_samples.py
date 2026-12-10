"""
Verification script: tests the trained model on sample test leaves and benchmarks CPU latency.
"""
import time
import json
from PIL import Image
import torch
import torch.nn.functional as F

from ml import config
from ml.model import load_inference_model
from ml.dataset import get_val_transforms


def run_benchmark():
    sample_dir = config.DATA_DIR / "sample_images"
    if not config.SCRIPTED_MODEL_PATH.exists() and not config.MODEL_SAVE_PATH.exists():
        print(f"❌ Error: No weights found in {config.WEIGHTS_DIR}")
        return

    print("=" * 70)
    print("🌿 CROPTRIAGE: LOCAL MODEL VERIFICATION & HCI CALIBRATION TEST")
    print("=" * 70)

    with open(config.CLASSES_PATH, "r") as f:
        classes = json.load(f)

    with open(config.DISEASE_INFO_PATH, "r") as f:
        disease_info = json.load(f)

    checkpoint_label = config.SCRIPTED_MODEL_PATH.name if config.SCRIPTED_MODEL_PATH.exists() else config.MODEL_SAVE_PATH.name
    print(f"📁 Model Checkpoint: {checkpoint_label}")
    print(f"🎯 Classes Loaded: {len(classes)} disease categories")
    print("⚡ Device: CPU (Local inference verification)")
    print("-" * 70)

    t_load_start = time.perf_counter()
    model = load_inference_model(
        num_classes=len(classes),
        scripted_path=config.SCRIPTED_MODEL_PATH,
        weights_path=config.MODEL_SAVE_PATH,
        device="cpu",
    )
    t_load_ms = (time.perf_counter() - t_load_start) * 1000
    print(f"⏱️ Model cold load time: {t_load_ms:.1f} ms\n")

    transform = get_val_transforms()
    image_files = sorted(list(sample_dir.glob("*.jpg")) + list(sample_dir.glob("*.png")) + list(sample_dir.glob("*.jpeg")))
    if not image_files:
        print(f"No sample images found in {sample_dir}")
        return

    for img_path in image_files:
        img = Image.open(img_path).convert("RGB")
        tensor = transform(img).unsqueeze(0)

        t0 = time.perf_counter()
        with torch.no_grad():
            logits = model(tensor)
            probs = F.softmax(logits, dim=1)[0]
        latency_ms = (time.perf_counter() - t0) * 1000

        conf, pred_idx = probs.max(0)
        confidence = conf.item() * 100
        class_name = classes[pred_idx.item()]
        info = disease_info.get(class_name, {})
        display_name = info.get("display_name", class_name)
        urgency = info.get("urgency", "Unknown")

        if confidence >= (config.HIGH_CONFIDENCE_THRESHOLD * 100):
            badge = "🟢 HIGH TRUST"
            action = "Direct diagnosis and immediate treatment intervention."
        elif confidence >= (config.MODERATE_CONFIDENCE_THRESHOLD * 100):
            badge = "🟡 MODERATE TRUST"
            action = "Probable diagnosis. Side-by-side symptom checklist verification recommended."
        else:
            badge = "🔴 UNCERTAIN (SAFETY REFUSAL)"
            action = "Confidence below safety threshold. Blind guess rejected. User advised to retake photo."

        print(f"📸 Image: {img_path.name}")
        print(f"   Diagnosis:    {display_name} ({class_name})")
        print(f"   Confidence:   {confidence:.2f}%")
        print(f"   HCI State:    {badge}")
        print(f"   Urgency:      {urgency}")
        print(f"   Latency:      {latency_ms:.1f} ms on CPU")
        print(f"   Action Guide: {action}")
        if info.get("organic_remedies"):
            print(f"   Top Remedy:   {info['organic_remedies'][0]}")
        print("-" * 70)


if __name__ == "__main__":
    run_benchmark()
