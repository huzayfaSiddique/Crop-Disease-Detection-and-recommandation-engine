"""
Prepare a deterministic, balanced Out-of-Scope (OOD) negative image pool for v2 training:
  1. Excluded Citrus fruits from citrus_pk_v1 (150 images)
  2. Unsupported crops from multi15_v1 (40 per each of 10 excluded crops = 400 images; skips Rice___Brown_Spot index 0 so it stays unseen)
  3. Everyday non-plant photos from imagenette2-160 (40 per each of 10 classes = 400 images)
  4. Synthetic graphic / UI / card / gradient images (100 images; never uses ml/data/sample_images/non_leaf_sample.jpg)
"""
import argparse
import csv
import json
import random
import shutil
import sys
from pathlib import Path
from typing import Dict, List

from PIL import Image, ImageDraw

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from common import PIPELINE_DIR, atomic_write_json, list_files_deterministic

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def generate_synthetic_graphics(out_dir: Path, count: int = 100, seed: int = 42) -> int:
    rng = random.Random(seed)
    out_dir.mkdir(parents=True, exist_ok=True)
    created = 0
    for i in range(count):
        w = rng.choice([256, 320, 400, 512])
        h = rng.choice([256, 320, 400, 512])
        bg = (rng.randint(0, 255), rng.randint(0, 255), rng.randint(0, 255))
        im = Image.new("RGB", (w, h), color=bg)
        draw = ImageDraw.Draw(im)

        pattern = i % 4
        if pattern == 0:
            # Logo / emblem-like geometric shapes on clean background
            for _ in range(rng.randint(3, 7)):
                c = (rng.randint(0, 255), rng.randint(0, 255), rng.randint(0, 255))
                x0, y0 = rng.randint(10, w // 2), rng.randint(10, h // 2)
                x1, y1 = rng.randint(x0 + 20, w - 10), rng.randint(y0 + 20, h - 10)
                if rng.random() < 0.5:
                    draw.ellipse([x0, y0, x1, y1], fill=c, outline=(255, 255, 255), width=2)
                else:
                    draw.rectangle([x0, y0, x1, y1], fill=c, outline=(0, 0, 0), width=2)
        elif pattern == 1:
            # UI card / document stripes & bars
            for y in range(20, h - 20, rng.randint(24, 48)):
                bar_w = rng.randint(w // 3, w - 30)
                c = (rng.randint(20, 240), rng.randint(20, 240), rng.randint(20, 240))
                draw.rectangle([15, y, 15 + bar_w, min(h - 5, y + rng.randint(10, 22))], fill=c)
        elif pattern == 2:
            # Grid / checkerboard texture
            step = rng.choice([24, 32, 48])
            c1 = (rng.randint(0, 255), rng.randint(0, 255), rng.randint(0, 255))
            c2 = (rng.randint(0, 255), rng.randint(0, 255), rng.randint(0, 255))
            for r, y in enumerate(range(0, h, step)):
                for col, x in enumerate(range(0, w, step)):
                    draw.rectangle([x, y, x + step, y + step], fill=c1 if (r + col) % 2 == 0 else c2)
        else:
            # Diagonal lines & text-like blocks
            for _ in range(rng.randint(6, 15)):
                c = (rng.randint(0, 255), rng.randint(0, 255), rng.randint(0, 255))
                draw.line(
                    [rng.randint(0, w), rng.randint(0, h), rng.randint(0, w), rng.randint(0, h)],
                    fill=c,
                    width=rng.randint(2, 6),
                )

        dst = out_dir / f"graphic_{i:04d}.png"
        im.save(dst, format="PNG")
        created += 1
    return created


def prepare_ood_pool(
    multi15_dir: Path,
    citrus_dir: Path,
    imagenette_dir: Path,
    label_mapping_v1: Path,
    out_root: Path,
    seed: int = 42,
) -> Dict[str, int]:
    rng = random.Random(seed)
    if out_root.exists():
        shutil.rmtree(out_root)
    out_root.mkdir(parents=True, exist_ok=True)

    counts: Dict[str, int] = {}

    # 1. Excluded Citrus Fruits (150 images)
    fruits_dst = out_root / "fruits"
    fruits_dst.mkdir(parents=True, exist_ok=True)
    fruit_files: List[Path] = []
    for p in list_files_deterministic(citrus_dir, IMAGE_EXTS):
        if "/Fruits/" in str(p).replace("\\", "/"):
            fruit_files.append(p)
    # Keep Fruits/Canker[0] unseen if desired? Better: keep Fruits/Canker first sorted file unseen for live OOD check!
    skipped_fruit = None
    for idx, p in enumerate(fruit_files):
        if "/Fruits/Canker/" in str(p).replace("\\", "/") and skipped_fruit is None:
            skipped_fruit = str(p)
            continue
        shutil.copy2(p, fruits_dst / f"fruit_{idx:04d}{p.suffix.lower()}")
    counts["citrus_fruits"] = len(list(fruits_dst.iterdir()))

    # 2. Unsupported crops from multi15_v1 (40 per excluded crop, excluding Chilli Nutrition Deficiency & Citrus)
    crops_dst = out_root / "unsupported_crops"
    crops_dst.mkdir(parents=True, exist_ok=True)
    v1_rows = list(csv.DictReader(open(label_mapping_v1, encoding="utf-8")))
    crop_dirs: Dict[str, List[Path]] = {}
    for r in v1_rows:
        if r["source_id"] == "multi15_v1" and r["decision"] == "exclude":
            crop = r["crop"].strip()
            if crop in ("Chilli", "Citrus"):
                continue
            crop_dirs.setdefault(crop, []).append(multi15_dir / r["raw_class_path"])

    crop_copied = 0
    for crop_name in sorted(crop_dirs.keys()):
        pool: List[Path] = []
        for d in sorted(crop_dirs[crop_name]):
            if not d.exists():
                continue
            d_files = list_files_deterministic(d, IMAGE_EXTS)
            # Keep Rice___Brown_Spot[0] unseen for local OOD probe
            if d.name == "Rice___Brown_Spot" and d_files:
                d_files = d_files[1:]
            pool.extend(d_files)
        pool.sort()
        chosen = pool if len(pool) <= 40 else rng.sample(pool, 40)
        for j, p in enumerate(chosen):
            shutil.copy2(p, crops_dst / f"{crop_name.lower()}_{j:03d}{p.suffix.lower()}")
            crop_copied += 1
    counts["unsupported_crops"] = crop_copied

    # 3. Everyday non-plant photos from imagenette2-160 (40 per each of 10 classes = 400)
    obj_dst = out_root / "everyday_objects"
    obj_dst.mkdir(parents=True, exist_ok=True)
    train_root = imagenette_dir / "imagenette2-160" / "train"
    if not train_root.exists():
        # Handle direct train/ if wrapper differs
        train_root = imagenette_dir / "train"
    if not train_root.exists():
        raise FileNotFoundError(f"Could not find imagenette train dir under {imagenette_dir}")

    obj_copied = 0
    for cls_dir in sorted(d for d in train_root.iterdir() if d.is_dir()):
        imgs = list_files_deterministic(cls_dir, IMAGE_EXTS)
        chosen = imgs if len(imgs) <= 40 else rng.sample(imgs, 40)
        for j, p in enumerate(chosen):
            shutil.copy2(p, obj_dst / f"{cls_dir.name}_{j:03d}{p.suffix.lower()}")
            obj_copied += 1
    counts["everyday_objects"] = obj_copied

    # 4. Synthetic graphics / UI / card / geometric patterns (100 images)
    gfx_dst = out_root / "synthetic_graphics"
    counts["synthetic_graphics"] = generate_synthetic_graphics(gfx_dst, count=100, seed=seed)

    counts["total_candidates"] = sum(counts.values())
    atomic_write_json(out_root / "ood_pool_summary.json", counts)
    return counts


def main() -> int:
    parser = argparse.ArgumentParser(description="Prepare balanced Out-of-Scope (OOD) negative image pool.")
    parser.add_argument("--multi15-dir", type=Path, default=PIPELINE_DIR / "data" / "raw" / "multi15_v1")
    parser.add_argument("--citrus-dir", type=Path, default=PIPELINE_DIR / "data" / "raw" / "citrus_pk_v1")
    parser.add_argument("--imagenette-dir", type=Path, default=PIPELINE_DIR / "data" / "raw" / "imagenette2_160")
    parser.add_argument("--v1-mapping", type=Path, default=PIPELINE_DIR / "config" / "label_mapping.csv")
    parser.add_argument("--out-dir", type=Path, default=PIPELINE_DIR / "data" / "raw" / "ood_pool_v2")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    counts = prepare_ood_pool(
        multi15_dir=args.multi15_dir,
        citrus_dir=args.citrus_dir,
        imagenette_dir=args.imagenette_dir,
        label_mapping_v1=args.v1_mapping,
        out_root=args.out_dir,
        seed=args.seed,
    )
    print("✅ Prepared OOD pool:", json.dumps(counts, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
