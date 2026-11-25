"""
CLI tool for testing the CropTriage model on any single image.
Usage:
    source .venv/bin/activate
    python -m ml.predict path/to/leaf.jpg
"""
import sys
import time
import json
from pathlib import Path
from PIL import Image
import torch
import torch.nn.functional as F

from ml import config
from ml.model import create_mobilenet_v3
from ml.dataset import get_val_transforms


def predict(image_path: str):
    img_file = Path(image_path)
    if not img_file.exists():
        print(f"❌ Error: Image file '{image_path}' not found.")
        sys.exit(1)

    # 1. Load classes and disease info
    with open(config.CLASSES_PATH, "r") as f:
        classes = json.load(f)

    with open(config.DISEASE_INFO_PATH, "r") as f:
        disease_info = json.load(f)

    # 2. Load model
    model = create_mobilenet_v3(num_classes=len(classes), pretrained=False)
    model.load_state_dict(torch.load(config.MODEL_SAVE_PATH, map_location="cpu"))
    model.eval()

    # 3. Preprocess image
    transform = get_val_transforms()
    try:
        img = Image.open(img_file).convert("RGB")
    except Exception as e:
        print(f"❌ Error loading image: {e}")
        sys.exit(1)

    tensor = transform(img).unsqueeze(0)

    # 4. Measure inference latency
    t0 = time.perf_counter()
    with torch.no_grad():
        logits = model(tensor)
        probs = F.softmax(logits, dim=1)[0]
    latency_ms = (time.perf_counter() - t0) * 1000

    # 5. Extract top 1 and top 3 predictions
    top3_vals, top3_indices = torch.topk(probs, 3)
    best_conf = top3_vals[0].item() * 100
    best_class = classes[top3_indices[0].item()]

    info = disease_info.get(best_class, {})
    display_name = info.get("display_name", best_class)
    urgency = info.get("urgency", "Unknown")

    # 6. HCI Confidence Calibration
    if best_conf >= (config.HIGH_CONFIDENCE_THRESHOLD * 100):
        badge = "🟢 HIGH TRUST"
        action_msg = "Safe for direct agronomic intervention."
    elif best_conf >= (config.MODERATE_CONFIDENCE_THRESHOLD * 100):
        badge = "🟡 MODERATE TRUST"
        action_msg = "Probable diagnosis. Please verify visual symptoms before applying treatments."
    else:
        badge = "🔴 UNCERTAIN (SAFETY REFUSAL)"
        action_msg = "Confidence below 60%. Blind guess rejected. User should retake photo."

    # 7. Print formatted diagnostic report
    print("\n" + "=" * 65)
    print("🌿 CROPTRIAGE: DIAGNOSTIC REPORT")
    print("=" * 65)
    print(f"📸 Image Tested:  {img_file.name}")
    print(f"🔍 Primary Match:  {display_name}")
    print(f"📊 Confidence:     {best_conf:.2f}%")
    print(f"🛡️ HCI Status:     {badge}")
    print(f"⚡ CPU Latency:    {latency_ms:.1f} ms")
    print(f"⚠️ Urgency Level:  {urgency}")
    print(f"💡 Action Guide:   {action_msg}")

    print("\n📈 Top 3 Probabilities:")
    for val, idx in zip(top3_vals, top3_indices):
        c_name = classes[idx.item()]
        d_name = disease_info.get(c_name, {}).get("display_name", c_name)
        print(f"   • {val.item()*100:5.2f}%  ->  {d_name}")

    if info.get("symptoms"):
        print("\n🔎 Key Visual Symptoms to Verify:")
        for s in info["symptoms"][:3]:
            print(f"   [ ] {s}")

    if info.get("organic_remedies"):
        print("\n🌱 Recommended Organic Remedies:")
        for r in info["organic_remedies"][:2]:
            print(f"   • {r}")

    if info.get("chemical_remedies") and best_conf >= (config.HIGH_CONFIDENCE_THRESHOLD * 100):
        print("\n🧪 Chemical Controls (Consult label precautions):")
        for c in info["chemical_remedies"][:2]:
            print(f"   • {c}")

    print("=" * 65 + "\n")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python -m ml.predict <path_to_image>")
        print("Example: python -m ml.predict ml/data/sample_images/yellow_leaf_curl.jpg")
        sys.exit(1)

    predict(sys.argv[1])
