"""
Local 5-crop inference script using the trained TorchScript model and preprocessing_config.json.
Supports single image path or directory batch verification.
"""
import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any, Dict

import torch
import torch.nn.functional as F
from PIL import Image, ImageOps
from torchvision import transforms

SCRIPT_DIR = Path(__file__).resolve().parent
PIPELINE_DIR = SCRIPT_DIR.parent
DEFAULT_MODEL_DIR = PIPELINE_DIR / "models" / "v2_five_crops_plus_ood"
FOCUS_FRACTION = 0.70
FOCUS_CHECK_FRACTION = 0.85


class PadToSquare:
    """Pad rectangular images to square to preserve leaf aspect ratio and edge lesions."""

    def __init__(self, fill=(114, 114, 114)):
        self.fill = fill

    def __call__(self, img: Image.Image) -> Image.Image:
        w, h = img.size
        m = max(w, h)
        pad_l = (m - w) // 2
        pad_t = (m - h) // 2
        pad_r = m - w - pad_l
        pad_b = m - h - pad_t
        return ImageOps.expand(img, border=(pad_l, pad_t, pad_r, pad_b), fill=self.fill)


def load_bundle(model_dir: Path):
    class_names = json.loads((model_dir / "class_names.json").read_text(encoding="utf-8"))
    pre_cfg = json.loads((model_dir / "preprocessing_config.json").read_text(encoding="utf-8"))
    model = torch.jit.load(str(model_dir / "model_scripted.pt"), map_location="cpu")
    model.eval()

    img_size = int(pre_cfg["image_size"])
    steps = []
    if pre_cfg.get("pad_to_square", True):
        steps.append(PadToSquare())
    steps.extend([
        transforms.Resize((img_size, img_size)),
        transforms.ToTensor(),
        transforms.Normalize(mean=pre_cfg["mean"], std=pre_cfg["std"]),
    ])
    tf = transforms.Compose(steps)
    return model, class_names, pre_cfg, tf


def predict_image(
    image_path: Path,
    model: torch.nn.Module,
    class_names: list,
    tf: transforms.Compose,
    rejection_threshold: float,
    top_k: int = 3,
    *,
    focus: bool = False,
) -> Dict[str, Any]:
    with Image.open(image_path) as im:
        img = ImageOps.exif_transpose(im).convert("RGB")
    if focus:
        close = score_view(center_view(img, FOCUS_FRACTION), model, class_names, tf, rejection_threshold, top_k)
        wider = score_view(center_view(img, FOCUS_CHECK_FRACTION), model, class_names, tf, rejection_threshold, top_k)
        latency = close["latency_ms"] + wider["latency_ms"]
        accepted = close["status"] == wider["status"] == "ACCEPTED"
        if accepted and close["raw_top1_class"] == wider["raw_top1_class"]:
            result = min((close, wider), key=lambda view: view["confidence"])
        else:
            result = close
            if close["status"] == "ACCEPTED" or wider["status"] == "ACCEPTED":
                result["status"] = "Uncertain / unsupported"
                result["crop"] = "Uncertain"
                result["disease"] = "Unsupported or non-leaf image"
                result["decision_reason"] = "views_disagree"
        result["latency_ms"] = round(latency, 2)
    else:
        result = score_view(img, model, class_names, tf, rejection_threshold, top_k)
    result["image"] = image_path.name
    return result


def center_view(image: Image.Image, fraction: float) -> Image.Image:
    """Keep the same fraction of each side of the EXIF-oriented image."""
    width, height = image.size
    cropped_width = max(1, round(width * fraction))
    cropped_height = max(1, round(height * fraction))
    left, top = (width - cropped_width) // 2, (height - cropped_height) // 2
    return image.crop((left, top, left + cropped_width, top + cropped_height))


def score_view(image, model, class_names, transform, threshold, top_k):
    tensor = transform(image).unsqueeze(0)

    t0 = time.perf_counter()
    with torch.no_grad():
        logits = model(tensor)
        probs = F.softmax(logits, dim=1)[0]
    latency_ms = (time.perf_counter() - t0) * 1000.0

    vals, idxs = torch.topk(probs, k=min(top_k, len(class_names)))
    top1_conf = float(vals[0].item())
    top1_class = class_names[idxs[0].item()]
    crop, disease = top1_class.split("___", 1)

    is_ood_class = top1_class.startswith("Out_of_Scope___")
    reason = "out_of_scope" if is_ood_class else "low_confidence" if top1_conf < threshold else None
    accepted = reason is None
    return {
        "status": "ACCEPTED" if accepted else "Uncertain / unsupported",
        "crop": crop if accepted else "Uncertain",
        "disease": disease if accepted else "Unsupported or non-leaf image",
        "decision_reason": reason,
        "raw_top1_class": top1_class,
        "confidence": round(top1_conf, 4),
        "latency_ms": round(latency_ms, 2),
        "top_k": [
            {"class_name": class_names[i.item()], "confidence": round(float(v.item()), 4)}
            for v, i in zip(vals, idxs)
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run local 5-crop leaf disease inference.")
    parser.add_argument("image", type=Path, help="Path to a leaf image file")
    parser.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL_DIR, help="Directory with model_scripted.pt & configs")
    parser.add_argument("--threshold", type=float, default=None, help="Override rejection threshold (defaults to preprocessing_config.json)")
    args = parser.parse_args()

    if not args.image.exists():
        print(f"Error: file not found: {args.image}", file=sys.stderr)
        return 1

    model, class_names, pre_cfg, tf = load_bundle(args.model_dir)
    thresh = args.threshold if args.threshold is not None else float(pre_cfg["rejection_threshold"])
    res = predict_image(args.image, model, class_names, tf, rejection_threshold=thresh)
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
