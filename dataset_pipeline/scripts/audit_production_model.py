"""Run the v2 reference scorer and real FastAPI routes on local images.

Run from the repository root with the backend environment. The default uses
FastAPI's in-process HTTP test client. Pass --api-url to measure over HTTP.
"""
import argparse
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
import csv
import json
import mimetypes
import os
from pathlib import Path
import platform
from statistics import median, quantiles
import sys
from time import perf_counter

import httpx
from fastapi.testclient import TestClient
from PIL import Image, ImageChops, ImageEnhance, ImageFilter, ImageOps, __version__ as pillow_version
import torch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from backend.app.config import HIGH_CONFIDENCE_THRESHOLD, MODEL_DIR
from backend.app.main import app
from dataset_pipeline.scripts.predict_five_crops import load_bundle, predict_image

OOD = "Out_of_Scope___Non_Leaf_or_Unsupported"
FORMATS = {".jpg", ".jpeg", ".png", ".webp"}
# Labels describe the supplied filenames and pilot metadata. The field
# photos lack independently verified diagnoses, and two identify only a crop.
STRESS = [
    "Tomato___Septoria_Leaf_Spot", "Tomato___Septoria_Leaf_Spot",
    "Tomato___Leaf_Blight", "Tomato___Leaf_Blight",
    "Potato___Late_Blight", "Potato___Late_Blight", "Potato___Early_Blight",
    "Wheat___Brown_Rust", "Wheat___Yellow_Rust", "Wheat",
    "Citrus___Canker", "Citrus___Canker", "Chilli",
] + [OOD] * 7 + [
    "Chilli___White_Spot", "Chilli___Healthy", "Citrus___Canker", "Citrus___Greening",
    "Potato___Early_Blight", "Potato___Late_Blight", "Tomato___Healthy", "Wheat___Yellow_Rust",
]
PILOT = {
    "septoria_leaf_spot.jpg": "Tomato___Septoria_Leaf_Spot",
    "healthy_tomato.jpg": "Tomato___Healthy",
    "early_blight.jpg": "Tomato___Leaf_Blight",
    "bacterial_spot.jpg": OOD,
    "yellow_leaf_curl.jpg": OOD,
    "non_leaf_sample.jpg": OOD,
}
OOD_CROP_HINTS = {
    "14_ood_citrus_canker_fruit.jpg": "Citrus",
    "15_ood_orange_blackspot_fruit.jpg": "Citrus",
    "16_ood_blood_orange.jpg": "Citrus",
    "17_ood_chilli_fruit.jpg": "Chilli",
}


@dataclass(frozen=True)
class Sample:
    path: Path
    truth: str | None
    label_source: str
    crop_hint: str
    source: str


def inputs(labels):
    groups = (
        ("stress", ROOT / "dataset_pipeline/data/internet_stress_test_20"),
        ("pilot", ROOT / "ml/data/sample_images"),
        ("pipeline", ROOT / "dataset_pipeline"),
        ("mobile", ROOT / "mobile/assets"),
        ("graphics", ROOT / "mobile/assets"),
        ("graphics", ROOT / "dataset_pipeline/models"),
    )
    images = {}
    aliases = {}
    exact_folders = {name.casefold(): name for name in labels}
    for group, directory in groups:
        for path in sorted(directory.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in FORMATS:
                continue
            if group == "pipeline" and any(part in {"models", "internet_stress_test_20"} for part in path.relative_to(directory).parts):
                continue
            if group == "mobile" and path.parent.name != "crops" and path.name != "leaf-example.jpg":
                continue
            rel = path.relative_to(ROOT).as_posix()
            digest = sha256(path.read_bytes()).hexdigest()
            if digest in images:
                original = images[digest].path.relative_to(ROOT).as_posix()
                if rel != original:
                    aliases[rel] = original
                continue
            if group == "stress" and path.name[:2].isdigit() and 1 <= int(path.name[:2]) <= len(STRESS):
                truth, rule = STRESS[int(path.name[:2]) - 1], "stress filename"
            elif group == "pilot" and path.name in PILOT:
                truth, rule = PILOT[path.name], "tomato pilot filename/scope"
            elif group == "graphics":
                truth, rule = OOD, "app artwork or training plot"
            else:
                truth = next((exact_folders[p.casefold()] for p in reversed(path.parent.parts) if p.casefold() in exact_folders), None)
                rule = "class folder" if truth else "unlabeled"
            crop = truth.split("___")[0] if truth and truth != OOD else OOD_CROP_HINTS.get(path.name, "Tomato")
            images[digest] = Sample(path, truth, rule, crop, group)
    return list(images.values()), aliases


def encode(image, format_name="PNG", **kwargs):
    stream = BytesIO()
    image.save(stream, format=format_name, **kwargs)
    return stream.getvalue()


def variations(sample):
    path = sample.path
    yield "original", path.name, mimetypes.guess_type(path)[0], path.read_bytes()
    if sample.truth is None or sample.truth == OOD:
        return
    with Image.open(path) as opened:
        image = ImageOps.exif_transpose(opened).convert("RGB")
    for name, factor in [("dark_35", 0.65), ("bright_35", 1.35)]:
        yield name, name + ".png", "image/png", encode(ImageEnhance.Brightness(image).enhance(factor))
    radius = max(1, min(image.size) * 0.009)
    yield "gaussian_blur", "blur.png", "image/png", encode(image.filter(ImageFilter.GaussianBlur(radius)))
    travel = max(2, int(image.width * 0.012))
    moved = [ImageChops.offset(image, round(travel * index / 4), 0) for index in range(-4, 5)]
    smeared = moved[0]
    for index, frame in enumerate(moved[1:], 2):
        smeared = Image.blend(smeared, frame, 1 / index)
    if image.width > 2 * travel:
        # Keep pixels from the original at the two edges; offset wraps there.
        smeared.paste(image.crop((0, 0, travel, image.height)), (0, 0))
        smeared.paste(image.crop((image.width - travel, 0, image.width, image.height)), (image.width - travel, 0))
    yield "motion_blur", "motion.png", "image/png", encode(smeared)
    for degrees in (90, 180, 270):
        rotated = image.rotate(degrees, expand=True)
        yield f"rotate_{degrees}", "rotate.png", "image/png", encode(rotated)
        tags = Image.Exif()
        tags[274] = {90: 6, 180: 3, 270: 8}[degrees]
        yield f"exif_{degrees}", "orientation.jpg", "image/jpeg", encode(rotated, "JPEG", quality=95, exif=tags)
    for quality in (30, 60):
        yield f"jpeg_{quality}", "compress.jpg", "image/jpeg", encode(image, "JPEG", quality=quality)
    width, height = image.size
    for name, x, y in (("crop_top_left", 0, 0), ("crop_bottom_right", round(width * .14), round(height * .14))):
        frame = image.crop((x, y, min(width, x + max(1, round(width * .86))), min(height, y + max(1, round(height * .86)))))
        yield name, "off_center.png", "image/png", encode(frame)


class CaptureScores:
    """Observe the real reference model's complete score vector without changing its output."""

    def __init__(self, model, labels):
        self.model = model
        self.labels = labels
        self.views = []

    def __call__(self, tensor):
        logits = self.model(tensor)
        probabilities = logits.softmax(dim=1)[0]
        top, order = probabilities.topk(2)
        self.views.append({
            "top1": self.labels[order[0]], "score": top[0].item(),
            "top2": self.labels[order[1]], "top2_score": top[1].item(),
            "margin": (top[0] - top[1]).item(),
            "entropy_nats": -(probabilities * probabilities.clamp_min(1e-30).log()).sum().item(),
            "ood_score": probabilities[self.labels.index(OOD)].item(),
        })
        return logits

    def run(self, name, data, transform, threshold, focused=False):
        self.views = []
        stream = BytesIO(data)
        stream.name = name
        result = predict_image(stream, self, self.labels, transform, threshold, focus=focused)
        representative = self.views[0]
        if focused and result["status"] == "ACCEPTED":
            representative = min(self.views, key=lambda v: round(v["score"], 4))
        return result, representative, self.views


def decision(result, expected_crop):
    reason = result["decision_reason"]
    if reason is None and expected_crop and result["crop"] != expected_crop:
        reason = "crop_mismatch"
    if reason:
        return "UNCERTAIN", reason
    return ("HIGH" if result["confidence"] >= HIGH_CONFIDENCE_THRESHOLD else "MODERATE"), None


def outcome(truth, prediction, accepted):
    if truth is None:
        return "Unlabeled"
    if truth == OOD:
        return "False Positive" if accepted else "Correct Reject"
    if not accepted:
        return "False Reject"
    if "___" not in truth:
        return "Crop-only Accept" if prediction.split("___")[0] == truth else "False Positive"
    return "Correct Accept" if truth == prediction else "False Positive"


def call_api(client, query, name, mime, data):
    start = perf_counter()
    response = client.post("/api/predict", params=query, files={"file": (name, data, mime)})
    return response, (perf_counter() - start) * 1000


def verify_api(response, reference, level, reason, view):
    if response.status_code != 200:
        return f"HTTP {response.status_code}"
    data = response.json()
    reference_top = [(entry["class_name"], entry["confidence"]) for entry in reference["top_k"]]
    api_top = [(entry["class_name"], entry["confidence"]) for entry in data["top3_predictions"]]
    checks = {
        "predicted_class": reference["raw_top1_class"], "confidence": reference["confidence"],
        "triage_level": level, "decision_reason": reason, "analysis_view": view,
    }
    wrong = [key for key, value in checks.items() if data[key] != value]
    if api_top != reference_top:
        wrong.append("top3_predictions")
    return ", ".join(wrong)


def evaluate(client, samples, scorer, transform, threshold, originals_only):
    rows = []
    for sample in samples:
        inputs_for_sample = variations(sample)
        if originals_only:
            inputs_for_sample = [next(inputs_for_sample)]
        for variant, name, mime, data in inputs_for_sample:
            full = scorer.run(name, data, transform, threshold)
            centered = scorer.run(name, data, transform, threshold, focused=True)
            with Image.open(BytesIO(data)) as image:
                flat = all(low == high for low, high in image.convert("RGB").getextrema())
            for mode, analysis, crop, view in (
                ("auto", full, None, "full"), ("crop", full, sample.crop_hint, "full"),
                ("center", centered, sample.crop_hint, "center"),
            ):
                ref, scores, views = analysis
                model_level, reason = decision(ref, crop)
                level = "REJECTED_UPLOAD" if flat else model_level
                query = {} if crop is None else {"crop": crop, "view": view}
                response, elapsed = call_api(client, query, name, mime, data)
                truth = sample.truth
                accepted = level in {"HIGH", "MODERATE"}
                if flat:
                    payload = response.json()
                    expected = response.status_code == 422 and payload.get("detail", {}) == {
                        "code": "flat_image",
                        "message": "The photo has no visible detail for analysis. Choose a clear leaf photo.",
                    }
                    parity_error = "" if expected else "uniform input was not rejected with the expected code"
                else:
                    parity_error = verify_api(response, ref, level, reason, view)
                rows.append({
                    "image": sample.path.relative_to(ROOT).as_posix(), "source": sample.source,
                    "variant": variant, "truth": truth, "label_source": sample.label_source, "mode": mode,
                    "crop_hint": crop, **scores, "model_triage": model_level, "triage": level,
                    "reason": "flat_image" if flat else reason,
                    "outcome": outcome(truth, scores["top1"], accepted),
                    "cross_crop": bool(accepted and truth and truth != OOD and scores["top1"].split("___")[0] != truth.split("___")[0]),
                    "reference_ms": ref["latency_ms"], "http_ms": round(elapsed, 2),
                    "http_status": response.status_code, "parity_error": parity_error,
                    "center_scores": json.dumps(views, separators=(",", ":")) if view == "center" else "",
                })
    return rows


def summarize(rows):
    outcomes = Counter(row["outcome"] for row in rows)
    accepted = [row for row in rows if row["triage"] in {"HIGH", "MODERATE", "ACCEPTED"}]
    leaf = [row for row in rows if row["truth"] and row["truth"] != OOD]
    known_leaf = [row for row in leaf if "___" in row["truth"]]
    labeled_ood = sum(row["truth"] == OOD for row in rows)
    return {
        "images": len(rows), "accepted": len(accepted), "outcomes": dict(outcomes),
        "known_supported_leaves": len(leaf), "exact_labeled_supported_leaves": len(known_leaf),
        "exact_correct": outcomes["Correct Accept"], "cross_crop_errors": sum(row["cross_crop"] for row in rows),
        "ood_total": labeled_ood, "ood_rejected": outcomes["Correct Reject"],
    }


def sweep(rows):
    for threshold in (.70, .75, .80, .85, .90, .95):
        for minimum_margin, entropy_cap in [(0, None), (.15, None), (.30, None), (0, .10), (0, .75), (0, 1.0)]:
            for mode in ("auto", "crop"):
                evaluated = []
                for row in rows:
                    if row["mode"] != mode:
                        continue
                    truth, winner = row["truth"], row["top1"]
                    accepted = (
                        winner != OOD and row["score"] >= threshold and row["margin"] >= minimum_margin
                        and (entropy_cap is None or row["entropy_nats"] <= entropy_cap)
                        and (mode == "auto" or winner.split("___")[0] == row["crop_hint"])
                    )
                    evaluated.append({
                        **row,
                        "triage": "ACCEPTED" if accepted else "UNCERTAIN",
                        "outcome": outcome(truth, winner, accepted),
                        "cross_crop": bool(accepted and truth and truth != OOD and winner.split("___")[0] != truth.split("___")[0]),
                    })
                yield {"mode": mode, "threshold": threshold, "minimum_margin": minimum_margin,
                       "entropy_cap": entropy_cap, **summarize(evaluated)}


def reliability(client):
    source = ROOT / "ml/data/sample_images/septoria_leaf_spot.jpg"
    with Image.open(source) as photo:
        rgb = photo.convert("RGB")
    white = Image.new("RGB", (8193, 2), "white")
    alpha = rgb.convert("RGBA")
    alpha.putalpha(160)
    portrait = rgb.resize((300, 200)).rotate(90, expand=True)
    tags = Image.Exif()
    tags[274] = 6
    fixtures = [
        ("corrupt JPEG", "corrupt.jpg", "image/jpeg", source.read_bytes()[:45], 400),
        ("text content", "text.jpg", "image/jpeg", b"plain text without an image signature", 400),
        ("oversize dimensions", "wide.png", "image/png", encode(white), 413),
        ("oversize bytes", "large.jpg", "image/jpeg", bytes(10 * 1024 * 1024 + 1), 413),
        ("wrong media type", "leaf.jpg", "image/png", source.read_bytes(), 415),
        ("WebP", "leaf.webp", "image/webp", encode(rgb, "WEBP", lossless=True), 200),
        ("RGB PNG", "leaf.png", "image/png", encode(rgb), 200),
        ("RGBA PNG", "alpha.png", "image/png", encode(alpha), 200),
        ("uniform RGB under alpha", "icon.png", "image/png",
         (ROOT / "mobile/assets/icons/leaf.png").read_bytes(), 422),
        ("EXIF portrait", "portrait.jpg", "image/jpeg", encode(portrait, "JPEG", exif=tags), 200),
    ]
    results = []
    for name, file_name, mime, data, expected in fixtures:
        response, elapsed = call_api(client, {}, file_name, mime, data)
        payload = response.json()
        results.append({"case": name, "expected": expected, "status": response.status_code,
                        "triage": payload.get("triage_level"), "class": payload.get("predicted_class"),
                        "ms": round(elapsed, 2)})
    return results


def dump_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def run(args):
    model, labels, settings, transform = load_bundle(MODEL_DIR)
    samples, duplicates = inputs(labels)
    threshold = settings["rejection_threshold"]
    context = httpx.Client(base_url=args.api_url, timeout=30) if args.api_url else TestClient(app)
    with context as client:
        health = client.get("/api/health").json()
        if not health.get("model_loaded") or health.get("supported_classes") != labels:
            raise RuntimeError("API bundle is not ready or class order differs from the local reference")
        # Warm TorchScript and the request path before measuring steady-state CPU latency.
        warm = ROOT / "ml/data/sample_images/septoria_leaf_spot.jpg"
        for _ in range(3):
            for query in ({}, {"view": "center", "crop": "Tomato"}):
                response, _ = call_api(client, query, warm.name, "image/jpeg", warm.read_bytes())
                response.raise_for_status()
        rows = evaluate(client, samples, CaptureScores(model, labels), transform, threshold, args.originals_only)
        edges = reliability(client)
    originals = [row for row in rows if row["variant"] == "original" and row["source"] != "graphics"]
    graphics = [row for row in rows if row["source"] == "graphics"]
    modes = ("auto", "crop", "center")
    by_mode = {mode: summarize([r for r in originals if r["mode"] == mode]) for mode in modes}
    sensitivity = {}
    for mode in modes:
        sensitivity[mode] = {}
        for variant in sorted({row["variant"] for row in rows}):
            group = [r for r in rows if r["variant"] == variant and r["mode"] == mode and r["truth"] and r["truth"] != OOD]
            if group:
                sensitivity[mode][variant] = {**summarize(group), "mean_top1": round(sum(r["score"] for r in group) / len(group), 4)}
    latencies = {}
    for mode in modes:
        times = [r["http_ms"] for r in originals if r["mode"] == mode]
        latencies[mode] = {"median_ms": round(median(times), 2), "p95_ms": round(quantiles(times, n=20, method="inclusive")[18], 2), "n": len(times)} if len(times) > 1 else {"n": len(times)}
    comparisons = {}
    for variant in sorted({r["variant"] for r in rows}):
        paired = {}
        for row in rows:
            if row["variant"] == variant and row["mode"] in ("crop", "center"):
                paired.setdefault(row["image"], {})[row["mode"]] = row
        comparisons[variant] = {
            "rescued_exact": [image for image, p in paired.items() if p["crop"]["outcome"] == "False Reject" and p["center"]["outcome"] == "Correct Accept"],
            "lost_exact": [image for image, p in paired.items() if p["crop"]["outcome"] == "Correct Accept" and p["center"]["outcome"] != "Correct Accept"],
            "new_false_positives": [image for image, p in paired.items() if p["crop"]["outcome"] != "False Positive" and p["center"]["outcome"] == "False Positive"],
        }
    parity_errors = sum(bool(r["parity_error"]) for r in rows)
    summary = {
        "environment": {"transport": "HTTP" if args.api_url else "FastAPI TestClient", "system": platform.system(),
                        "python": platform.python_version(), "torch": torch.__version__, "pillow": pillow_version,
                        "threads": torch.get_num_threads(), "omp_num_threads": os.getenv("OMP_NUM_THREADS"),
                        "model_sha256": sha256((MODEL_DIR / "model_scripted.pt").read_bytes()).hexdigest()},
        "sources": dict(Counter(sample.source for sample in samples)), "duplicate_assets": duplicates,
        "requests": len(rows), "parity_errors": parity_errors, "originals_by_mode": by_mode,
        "perturbations": sensitivity, "center_comparison": comparisons, "latency": latencies, "api_edge_cases": edges,
        "graphics_controls": {mode: summarize([r for r in graphics if r["mode"] == mode]) for mode in modes},
        "graphics_model_accepts_before_upload_validation": {
            mode: sum(r["mode"] == mode and r["model_triage"] != "UNCERTAIN" for r in graphics) for mode in modes
        },
    }
    args.output_dir.mkdir(parents=True, exist_ok=True)
    dump_csv(args.output_dir / "predictions.csv", rows)
    dump_csv(args.output_dir / "threshold_sweep.csv", list(sweep(originals)))
    (args.output_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: summary[key] for key in ("sources", "requests", "parity_errors", "originals_by_mode", "latency")}, indent=2))
    print(f"Upload edge cases: {sum(case['status'] == case['expected'] for case in edges)}/{len(edges)} passed")
    print(f"Artifacts: {args.output_dir}")
    return int(bool(parity_errors) or any(case["status"] != case["expected"] for case in edges))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-url", help="Optional URL for the running local API")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "docs/model-audit")
    parser.add_argument("--originals-only", action="store_true", help="Skip image perturbations for a quick verification")
    sys.exit(run(parser.parse_args()))
