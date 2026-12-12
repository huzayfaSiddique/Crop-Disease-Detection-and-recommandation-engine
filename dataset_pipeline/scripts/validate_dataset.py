"""
Phase F: Hard validation gates for the built Five-Crop Leaf Disease dataset.
Verifies schema, file/checksum integrity, zero group/pixel-hash/near-dup leakage across splits,
crop & healthy coverage, attribution/provenance, and split ratio balance.
"""
import argparse
import csv
import json
import sys
import zipfile
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

import imagehash
from PIL import Image, ImageFile

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from common import (
    PIPELINE_DIR,
    atomic_write_json,
    check_safe_relpath,
    compute_sha256_file,
    load_config,
)

ImageFile.LOAD_TRUNCATED_IMAGES = False


def validate_run(
    cfg: Dict[str, Any],
    run_dir: Path,
    mapping_path: Path,
    verify_export_hashes: bool = True,
    verify_near_dups: bool = True,
    accept_split_deviation: bool = False,
) -> Dict[str, Any]:
    errors: List[str] = []
    warnings: List[str] = []

    dataset_dir = run_dir / "dataset"
    manifest_path = run_dir / "manifest.csv"
    class_names_path = run_dir / "class_names.json"
    class_to_idx_path = run_dir / "class_to_index.json"

    for req_p in (dataset_dir, manifest_path, class_names_path, class_to_idx_path):
        if not req_p.exists():
            errors.append(f"Missing required artifact: {req_p}")

    if errors:
        return {"passed": False, "errors": errors, "warnings": warnings}

    with open(class_names_path, "r", encoding="utf-8") as f:
        class_names: List[str] = json.load(f)
    with open(class_to_idx_path, "r", encoding="utf-8") as f:
        class_to_index: Dict[str, int] = json.load(f)

    # 1. Check class_names sorting and class_to_index consistency
    if class_names != sorted(class_names):
        errors.append("class_names.json is not strictly sorted.")
    expected_map = {c: i for i, c in enumerate(class_names)}
    if class_to_index != expected_map:
        errors.append("class_to_index.json does not match zero-based sorted order of class_names.json.")

    # 2. Check crop coverage (all 5 allowed crops, no extra, healthy + disease per crop, plus OOD class if configured)
    allowed_crops = set(cfg["allowed_crops"])
    ood_class_name = cfg.get("ood_class_name")
    ood_seen = False
    seen_crops: Set[str] = set()
    crop_has_healthy: Dict[str, bool] = defaultdict(bool)
    crop_has_disease: Dict[str, bool] = defaultdict(bool)

    for c in class_names:
        if ood_class_name and c == ood_class_name:
            ood_seen = True
            continue
        if "___" not in c:
            errors.append(f"Invalid canonical class name (missing '___'): {c}")
            continue
        crop, disease = c.split("___", 1)
        seen_crops.add(crop)
        if crop not in allowed_crops:
            errors.append(f"Extra/disallowed crop in class_names: {c}")
        if disease.lower() == "healthy":
            crop_has_healthy[crop] = True
        else:
            crop_has_disease[crop] = True

    if seen_crops != allowed_crops:
        errors.append(f"Crop mismatch: expected {sorted(allowed_crops)}, got {sorted(seen_crops)}")
    if ood_class_name and not ood_seen:
        errors.append(f"Configured OOD class '{ood_class_name}' is missing from class_names.json.")
    for crop in sorted(allowed_crops):
        if not crop_has_healthy[crop]:
            errors.append(f"Crop '{crop}' is missing a Healthy class.")
        if not crop_has_disease[crop]:
            errors.append(f"Crop '{crop}' is missing any Disease class.")

    # 3. Verify every split directory exists and has every class non-empty
    actual_files_set: Set[str] = set()
    for sp in ("train", "validation", "test"):
        sp_dir = dataset_dir / sp
        if not sp_dir.exists():
            errors.append(f"Missing split directory: {sp_dir}")
            continue
        sp_classes = sorted(d.name for d in sp_dir.iterdir() if d.is_dir())
        if sp_classes != class_names:
            errors.append(f"Split '{sp}' class directories differ from class_names.json")
        for c in class_names:
            c_dir = sp_dir / c
            if not c_dir.exists():
                continue
            imgs = [p for p in c_dir.iterdir() if p.is_file()]
            if not imgs:
                errors.append(f"Empty class directory: {sp}/{c}")
            for p in imgs:
                actual_files_set.add(f"{sp}/{c}/{p.name}")

    # 4. Validate manifest.csv rows, paths, checksums, leakage
    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest_rows = list(csv.DictReader(f))

    if not manifest_rows:
        errors.append("manifest.csv is empty.")

    manifest_paths: Set[str] = set()
    group_splits: Dict[str, Set[str]] = defaultdict(set)
    pixel_splits: Dict[str, Set[str]] = defaultdict(set)
    orig_sha_splits: Dict[str, Set[str]] = defaultdict(set)
    pixel_classes: Dict[str, Set[str]] = defaultdict(set)
    split_counts: Dict[str, int] = defaultdict(int)
    phash_records: List[Tuple[int, str, str]] = []

    for row in manifest_rows:
        rel = row["relative_path"]
        sp = row["split"]
        cls_name = row["class_name"]
        try:
            check_safe_relpath(rel)
        except ValueError as exc:
            errors.append(f"Invalid manifest relative_path: {exc}")
            continue

        if rel in manifest_paths:
            errors.append(f"Duplicate relative_path in manifest: {rel}")
        manifest_paths.add(rel)

        if cls_name not in class_to_index or int(row["class_index"]) != class_to_index[cls_name]:
            errors.append(f"Class index mismatch for {rel}: {cls_name} vs {row['class_index']}")

        if not row.get("source_id") or not row.get("source_relative_path"):
            errors.append(f"Broken provenance in manifest row: {rel}")

        full_p = dataset_dir / rel
        if not full_p.exists():
            errors.append(f"Manifest references missing file: {rel}")
            continue

        if verify_export_hashes:
            actual_sha = compute_sha256_file(full_p)
            if actual_sha != row["export_sha256"]:
                errors.append(f"Checksum mismatch for {rel}")
            try:
                with Image.open(full_p) as im:
                    im.load()
                    if verify_near_dups:
                        ph = int(str(imagehash.phash(im, hash_size=8)), 16)
                        phash_records.append((ph, sp, rel))
            except Exception as exc:
                errors.append(f"Unreadable exported image {rel}: {exc}")

        group_splits[row["group_id"]].add(sp)
        pixel_splits[row["pixel_sha256"]].add(sp)
        orig_sha_splits[row["original_sha256"]].add(sp)
        pixel_classes[row["pixel_sha256"]].add(cls_name)
        split_counts[sp] += 1

    if manifest_paths != actual_files_set:
        extra_files = actual_files_set - manifest_paths
        missing_files = manifest_paths - actual_files_set
        errors.append(
            f"Manifest/filesystem mismatch: {len(extra_files)} untracked files, {len(missing_files)} missing files."
        )

    for gid, sps in group_splits.items():
        if len(sps) > 1:
            errors.append(f"Group leakage across splits for group_id={gid}: {sorted(sps)}")
    for psha, sps in pixel_splits.items():
        if len(sps) > 1:
            errors.append(f"Pixel-hash leakage across splits: {psha}")
    for osha, sps in orig_sha_splits.items():
        if len(sps) > 1:
            errors.append(f"Original-hash leakage across splits: {osha}")
    for psha, clss in pixel_classes.items():
        if len(clss) > 1:
            errors.append(f"Conflicting class labels for pixel_sha256={psha}: {sorted(clss)}")

    # Cross-split near-duplicate check via 6-band index
    if verify_near_dups and phash_records:
        widths = [11, 11, 11, 11, 10, 10]
        thresh = int(cfg["phash_hamming_threshold"])
        bands: Dict[Tuple[int, int], List[int]] = defaultdict(list)
        for i, (ph, _, _) in enumerate(phash_records):
            shift = 0
            for b_idx, w in enumerate(widths):
                mask = (1 << w) - 1
                bands[(b_idx, (ph >> shift) & mask)].append(i)
                shift += w
        seen_pairs: Set[Tuple[int, int]] = set()
        for i, (ph_i, sp_i, rel_i) in enumerate(phash_records):
            shift = 0
            cand_js: Set[int] = set()
            for b_idx, w in enumerate(widths):
                mask = (1 << w) - 1
                for j in bands[(b_idx, (ph_i >> shift) & mask)]:
                    if j > i:
                        cand_js.add(j)
                shift += w
            for j in cand_js:
                if (i, j) in seen_pairs:
                    continue
                seen_pairs.add((i, j))
                ph_j, sp_j, rel_j = phash_records[j]
                if sp_i != sp_j and (ph_i ^ ph_j).bit_count() <= thresh:
                    errors.append(
                        f"Near-duplicate across splits (dist={(ph_i ^ ph_j).bit_count()}): {rel_i} vs {rel_j}"
                    )

    # 5. Check mapping completeness (no unresolved included labels)
    if mapping_path.exists():
        with open(mapping_path, "r", encoding="utf-8") as f:
            m_rows = list(csv.DictReader(f))
        for mr in m_rows:
            if mr["decision"].strip().lower() == "include":
                if not mr["crop"].strip() or not mr["disease"].strip():
                    errors.append(f"Unresolved label in included mapping row: {mr}")
                cls_lbl = f"{mr['crop'].strip()}___{mr['disease'].strip()}"
                if ood_class_name and cls_lbl == ood_class_name:
                    if mr["organ"].strip().lower() not in ("leaf", "non_leaf_or_unsupported"):
                        errors.append(f"Invalid organ for included OOD row: {mr}")
                elif mr["organ"].strip().lower() != "leaf":
                    errors.append(f"Non-leaf included in mapping: {mr}")

    # 6. Check split ratio deviations
    total = sum(split_counts.values())
    warn_pp = float(cfg.get("split_deviation_warn_pp", 5.0))
    actual_ratios: Dict[str, float] = {}
    for sp in ("train", "validation", "test"):
        pct = (split_counts[sp] * 100.0 / total) if total else 0.0
        target_pct = float(cfg["split_ratios"][sp]) * 100.0
        actual_ratios[sp] = round(pct, 2)
        diff = abs(pct - target_pct)
        if diff > warn_pp:
            msg = f"Split '{sp}' actual={pct:.2f}% vs target={target_pct:.2f}% (deviation {diff:.2f}pp > {warn_pp}pp)"
            if accept_split_deviation:
                warnings.append(msg)
            else:
                warnings.append(msg)

    report = {
        "passed": len(errors) == 0,
        "run_dir": str(run_dir),
        "total_images": total,
        "num_classes": len(class_names),
        "split_counts": dict(split_counts),
        "split_percentages": actual_ratios,
        "errors": errors,
        "warnings": warnings,
    }
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Phase F: Validate built dataset against strict quality gates.")
    parser.add_argument("--config", type=Path, default=PIPELINE_DIR / "config" / "pipeline.json", help="Path to pipeline.json")
    parser.add_argument("--run-dir", type=Path, default=None, help="Run directory (defaults to reports/latest_run.json)")
    parser.add_argument("--mapping", type=Path, default=PIPELINE_DIR / "config" / "label_mapping.csv", help="Path to label_mapping.csv")
    parser.add_argument("--skip-hash-check", action="store_true", help="Skip re-hashing every exported file")
    parser.add_argument("--accept-split-deviation", action="store_true", help="Acknowledge split deviations caused by grouping")
    args = parser.parse_args()

    cfg = load_config(args.config)
    reports_dir = PIPELINE_DIR / cfg.get("reports_subdir", "reports")
    run_dir = args.run_dir
    if run_dir is None:
        latest_p = reports_dir / "latest_run.json"
        if not latest_p.exists():
            raise FileNotFoundError(f"No latest_run.json found in {reports_dir}; specify --run-dir explicitly.")
        run_dir = Path(json.loads(latest_p.read_text(encoding="utf-8"))["run_dir"])

    report = validate_run(
        cfg,
        run_dir=run_dir,
        mapping_path=args.mapping,
        verify_export_hashes=not args.skip_hash_check,
        verify_near_dups=not args.skip_hash_check,
        accept_split_deviation=args.accept_split_deviation,
    )

    out_path = reports_dir / "validation_report.json"
    atomic_write_json(out_path, report)
    print(f"📋 Validation report written: {out_path}")
    print(f"   Passed: {report['passed']} | Total images: {report['total_images']} | Classes: {report['num_classes']}")
    for w in report["warnings"]:
        print(f"   ⚠️ WARNING: {w}")
    for e in report["errors"]:
        print(f"   ❌ ERROR: {e}")

    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
