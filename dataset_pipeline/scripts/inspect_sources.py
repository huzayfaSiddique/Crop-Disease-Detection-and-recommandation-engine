"""
Phase B: Inspect actual folder structures, file types, class counts, and generate contact sheets
before any filtering or label mapping decisions are made.
"""
import argparse
import csv
import os
import random
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from PIL import Image, ImageDraw, ImageOps

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from common import PIPELINE_DIR, load_config

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}
SPLIT_NAMES = {"train", "training", "val", "valid", "validation", "test", "testing"}
KNOWN_CROPS = {
    "tomato": "Tomato",
    "potato": "Potato",
    "wheat": "Wheat",
    "citrus": "Citrus",
    "orange": "Citrus",
    "mandarin": "Citrus",
    "kinnow": "Citrus",
    "lemon": "Citrus",
    "chilli": "Chilli",
    "chili": "Chilli",
    "pepper": "Pepper_Review",
    "bell": "Bell_Pepper",
    "cashew": "Cashew",
    "cassava": "Cassava",
    "maize": "Maize",
    "corn": "Maize",
    "papaya": "Papaya",
    "sugarcane": "Sugarcane",
    "rice": "Rice",
    "grapes": "Grapes",
    "grape": "Grapes",
    "groundnut": "Groundnut",
    "cotton": "Cotton",
    "soyabean": "Soyabean",
    "soybean": "Soyabean",
}


def infer_metadata_from_path(rel_path: str) -> Tuple[str, str, str, str]:
    """
    Heuristically infer (crop, disease, organ, existing_split) from path components only.
    Does not inspect filenames so filename tokens cannot cause false substring matches.
    """
    parts = [p for p in Path(rel_path).parts if p]
    existing_split = ""
    for p in parts:
        if p.lower() in SPLIT_NAMES:
            existing_split = p.lower()
            break

    organ = "unknown"
    for p in parts:
        pl = p.lower()
        if "fruit" in pl:
            organ = "fruit"
        elif "leaf" in pl or "leaves" in pl:
            organ = "leaf"
        elif "stem" in pl:
            organ = "stem"
        elif "root" in pl:
            organ = "root"
        elif "mask" in pl or "annot" in pl:
            organ = "mask_or_annotation"

    crop = "UNKNOWN"
    disease = "UNKNOWN"

    # Check path parts for crop keywords (exact token match on delimiters)
    for p in parts:
        if "___" in p:
            c_part, d_part = p.split("___", 1)
            c_tokens = re.split(r"[^a-zA-Z0-9]+", c_part.lower())
            for tok in c_tokens:
                if tok in KNOWN_CROPS:
                    crop = KNOWN_CROPS[tok]
                    disease = d_part.strip()
                    break
            if crop != "UNKNOWN":
                break

    if crop == "UNKNOWN":
        for p in parts:
            tokens = re.split(r"[^a-zA-Z0-9]+", p.lower())
            for tok in tokens:
                if tok in KNOWN_CROPS:
                    crop = KNOWN_CROPS[tok]
                    break
            if crop != "UNKNOWN":
                break

    if disease == "UNKNOWN" and parts:
        last = parts[-1]
        if last.lower() not in SPLIT_NAMES and last.lower() not in ("leaves", "fruits", "leaf", "fruit"):
            disease = last

    return crop, disease, organ, existing_split


def build_bounded_tree(root: Path, max_depth: int = 4) -> List[str]:
    lines: List[str] = [f"{root.name}/"]
    if not root.exists():
        return [f"{root} [MISSING]"]

    def _walk(curr: Path, depth: int, prefix: str) -> None:
        if depth > max_depth:
            return
        entries = sorted(curr.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
        dirs = [e for e in entries if e.is_dir()]
        files = [e for e in entries if e.is_file()]
        for d in dirs:
            img_cnt = sum(1 for x in d.iterdir() if x.is_file() and x.suffix.lower() in IMAGE_EXTS)
            other_cnt = sum(1 for x in d.iterdir() if x.is_file() and x.suffix.lower() not in IMAGE_EXTS)
            info = f" (imgs={img_cnt}, other={other_cnt})" if (img_cnt or other_cnt) else ""
            lines.append(f"{prefix}├── {d.name}/{info}")
            _walk(d, depth + 1, prefix + "│   ")
        if files and depth == 1:
            for f in files[:15]:
                lines.append(f"{prefix}├── {f.name}")
            if len(files) > 15:
                lines.append(f"{prefix}└── ... ({len(files) - 15} more files)")

    _walk(root, 1, "")
    return lines


def make_contact_sheet(image_paths: List[Path], out_path: Path, title: str, seed: int = 42, sample_n: int = 12) -> None:
    if not image_paths:
        return
    rng = random.Random(seed)
    chosen = list(image_paths) if len(image_paths) <= sample_n else rng.sample(image_paths, sample_n)
    cols = 4
    rows = (len(chosen) + cols - 1) // cols
    cell = 160
    header_h = 34
    canvas = Image.new("RGB", (cols * cell, header_h + rows * cell), color=(245, 245, 245))
    draw = ImageDraw.Draw(canvas)
    draw.text((8, 8), f"{title} (showing {len(chosen)}/{len(image_paths)})", fill=(20, 20, 20))

    for idx, img_p in enumerate(chosen):
        r, c = divmod(idx, cols)
        x0, y0 = c * cell, header_h + r * cell
        try:
            with Image.open(img_p) as im:
                im = ImageOps.exif_transpose(im).convert("RGB")
                im.thumbnail((cell - 8, cell - 24))
                canvas.paste(im, (x0 + 4, y0 + 4))
        except Exception:
            draw.rectangle([x0 + 4, y0 + 4, x0 + cell - 4, y0 + cell - 20], outline=(200, 0, 0))
            draw.text((x0 + 8, y0 + 16), "CORRUPT", fill=(200, 0, 0))
        label = img_p.name[:20]
        draw.text((x0 + 4, y0 + cell - 16), label, fill=(40, 40, 40))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, format="JPEG", quality=88)


def inspect_sources(cfg: Dict[str, Any], generate_sheets: bool = True) -> None:
    reports_dir = PIPELINE_DIR / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    sheets_dir = reports_dir / "contact_sheets"
    if generate_sheets and sheets_dir.exists():
        for old in sheets_dir.glob("*.jpg"):
            old.unlink()

    tree_lines: List[str] = []
    raw_rows: List[Dict[str, Any]] = []
    unknown_rows: List[Dict[str, Any]] = []

    for source_id, src_cfg in cfg["sources"].items():
        src_root = Path(src_cfg["local_extracted_path"])
        tree_lines.append("=" * 80)
        tree_lines.append(f"SOURCE: {source_id} -> {src_root}")
        tree_lines.append("=" * 80)

        if not src_root.exists() or not any(src_root.iterdir()):
            tree_lines.append("[NOT FOUND OR EMPTY]")
            continue

        tree_lines.extend(build_bounded_tree(src_root, max_depth=5))
        tree_lines.append("")
        tree_lines.append("--- Distinct Leaf/Class Directories ---")

        dir_files: Dict[Path, Tuple[List[Path], List[Path]]] = defaultdict(lambda: ([], []))
        for dirpath, dirnames, filenames in os.walk(src_root, followlinks=False):
            dirnames.sort()
            filenames.sort()
            if not filenames:
                continue
            dp = Path(dirpath)
            imgs = [dp / f for f in filenames if Path(f).suffix.lower() in IMAGE_EXTS]
            others = [dp / f for f in filenames if Path(f).suffix.lower() not in IMAGE_EXTS]
            if imgs or others:
                dir_files[dp] = (imgs, others)

        for dp in sorted(dir_files.keys()):
            rel_class = str(dp.relative_to(src_root)).replace("\\", "/")
            imgs, others = dir_files[dp]
            crop, disease, organ, split = infer_metadata_from_path(rel_class)
            tree_lines.append(f"  {rel_class} [imgs={len(imgs)}, non_imgs={len(others)}]")

            raw_rows.append({
                "source_id": source_id,
                "relative_class_path": rel_class,
                "inferred_crop": crop,
                "inferred_disease": disease,
                "inferred_organ": organ,
                "image_count": len(imgs),
                "non_image_count": len(others),
                "existing_split": split,
            })

            if crop in ("UNKNOWN", "Pepper_Review") or organ in ("unknown", "mask_or_annotation") and crop in cfg["allowed_crops"]:
                reason = []
                if crop == "UNKNOWN":
                    reason.append("unrecognized_crop")
                elif crop == "Pepper_Review":
                    reason.append("pepper_requires_chilli_vs_bell_verification")
                if organ == "unknown":
                    reason.append("organ_not_explicit_in_path")
                elif organ == "mask_or_annotation":
                    reason.append("mask_or_annotation_folder")
                if reason:
                    unknown_rows.append({
                        "source_id": source_id,
                        "relative_class_path": rel_class,
                        "image_count": len(imgs),
                        "non_image_count": len(others),
                        "reason": ";".join(reason),
                    })

            if generate_sheets and imgs:
                # Generate contact sheets for allowed crops, Pepper_Review, and Citrus
                if crop in cfg["allowed_crops"] or crop in ("Pepper_Review", "Bell_Pepper") or source_id == "citrus_pk_v1":
                    safe_name = re.sub(r"[^a-zA-Z0-9_.-]+", "_", f"{source_id}__{rel_class}")
                    make_contact_sheet(
                        imgs,
                        sheets_dir / f"{safe_name}.jpg",
                        title=f"{source_id} | {rel_class}",
                        seed=cfg["seed"],
                        sample_n=12,
                    )

    (reports_dir / "source_tree.txt").write_text("\n".join(tree_lines) + "\n", encoding="utf-8")

    with open(reports_dir / "raw_class_counts.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "source_id",
                "relative_class_path",
                "inferred_crop",
                "inferred_disease",
                "inferred_organ",
                "image_count",
                "non_image_count",
                "existing_split",
            ],
        )
        writer.writeheader()
        writer.writerows(raw_rows)

    with open(reports_dir / "unknown_labels.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["source_id", "relative_class_path", "image_count", "non_image_count", "reason"],
        )
        writer.writeheader()
        writer.writerows(unknown_rows)

    print(f"✅ Wrote {reports_dir / 'source_tree.txt'}")
    print(f"✅ Wrote {reports_dir / 'raw_class_counts.csv'} ({len(raw_rows)} directories)")
    print(f"✅ Wrote {reports_dir / 'unknown_labels.csv'} ({len(unknown_rows)} entries)")
    if generate_sheets:
        sheet_cnt = len(list(sheets_dir.glob("*.jpg")))
        print(f"✅ Generated {sheet_cnt} contact sheets in {sheets_dir}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Phase B: Inspect raw dataset sources and generate contact sheets.")
    parser.add_argument("--config", type=Path, default=PIPELINE_DIR / "config" / "pipeline.json", help="Path to pipeline.json")
    parser.add_argument("--no-sheets", action="store_true", help="Skip generating contact sheets")
    args = parser.parse_args()

    cfg = load_config(args.config)
    inspect_sources(cfg, generate_sheets=not args.no_sheets)
    return 0


if __name__ == "__main__":
    sys.exit(main())
