"""
Phase G & H: Atomically package validated dataset deliverables for Kaggle
with CRC verification, dataset card, attribution, checksums, and optional gated upload.
"""
import argparse
import csv
import json
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from common import PIPELINE_DIR, atomic_write_json, check_safe_relpath, compute_sha256_file, load_config


def build_attribution_md(cfg: Dict[str, Any], source_inv: Dict[str, Any]) -> str:
    m15 = cfg["sources"]["multi15_v1"]
    cpk = cfg["sources"]["citrus_pk_v1"]
    lines = [
        "# Dataset Attribution & License Review",
        "",
        "## Primary & Secondary Data Sources",
        "",
        f"### 1. `{m15['source_id']}` — {m15['name']}",
        f"- **Authors / Maintainers**: {m15['authors']}",
        f"- **URL**: {m15['url']}",
        f"- **DOI**: https://doi.org/{m15['doi']}",
        f"- **Mendeley Wrapper License**: {m15['license_short']} ({m15['license_url']})",
        "- **Upstream Sources Reported by Record**: CCMT, PSMCMD, S2R, Multi Crop Plant Disease, PlantVillage, SAR-CLD-2024, Bangladeshi dataset, Soyabean dataset, plus field-captured images.",
        "- **Rights Note**: As an aggregated collection, the Mendeley CC BY 4.0 wrapper license covers the compilation, while individual upstream datasets may carry separate third-party attribution or non-commercial/share-alike conditions. Keep Kaggle visibility **Private** unless every selected subset's upstream license is individually cleared for public redistribution.",
        "",
        f"### 2. `{cpk['source_id']}` — {cpk['name']}",
        f"- **Authors / Domain Supervision**: {cpk['authors']}",
        f"- **URL**: {cpk['url']}",
        f"- **DOI**: https://doi.org/{cpk['doi']}",
        "- **Associated Article**: https://doi.org/10.1016/j.dib.2019.104340 (Data in Brief, 2019; links to v2 while v1 was selected per project specification).",
        f"- **License**: {cpk['license_short']} ({cpk['license_url']})",
        "- **Region**: Sargodha, Punjab, Pakistan.",
    ]
    if cfg.get("ood_class_name"):
        lines.extend([
            "",
            f"### 3. `{cfg['ood_class_name']}` Negative / Out-of-Scope Pool",
            "- **Citrus Fruits (`citrus_pk_v1/Citrus/Fruits/*`)**: Excluded fruit images repurposed strictly into the `Out_of_Scope` negative class.",
            "- **Unsupported Crops (`multi15_v1`)**: Sampled leaves from excluded crops (`Cashew`, `Cassava`, `Cotton`, `Grape`, `Groundnut`, `Maize`, `Papaya`, `Rice`, `Soyabean`, `Sugarcane`).",
            "- **Everyday Non-Plant Objects (`Imagenette2-160`, Fast.ai / ImageNet public subset)**: Sampled everyday non-plant object photographs.",
            "- **Synthetic Graphic/UI Patterns**: Procedurally generated geometric/UI/grid cards to deter logo/screenshot false accepts.",
        ])
    lines.extend([
        "",
        "## Modifications Applied in This Derived Dataset",
        "- Filtered strictly to five crops (`Tomato`, `Potato`, `Wheat`, `Citrus`, `Chilli`) and leaf photographs only (excluded all fruit folders, non-selected crops, and non-image files).",
        "- Normalized class labels into `Crop___Disease_Name` format, decoded RGB pixels, stripped EXIF/GPS metadata, deduplicated globally via SHA-256 and 64-bit pHash clustering, and quarantined conflicting duplicates.",
        "- Partitioned into leakage-aware 70/15/15 train/validation/test splits keeping visual/sibling groups intact.",
    ])
    return "\n".join(lines) + "\n"


def build_dataset_card_md(
    cfg: Dict[str, Any],
    quality: Dict[str, Any],
    val_report: Dict[str, Any],
    split_rows: List[Dict[str, str]],
) -> str:
    lines = [
        "# Five Crop Leaf Disease Classification",
        "",
        "## Overview",
        "Curated, deduplicated, leaf-only image classification dataset covering **five crops** (`Tomato`, `Potato`, `Wheat`, `Citrus`, `Chilli`) assembled from two Mendeley Data repositories for educational HCI plant-health decision support research.",
        "",
        "> **Intended Use & Disclaimer**: Intended solely for academic research and educational HCI prototyping. It is **not** a certified agricultural or plant-pathology diagnostic tool.",
        "",
        "## Sources & Credits",
        f"- **Primary (`multi15_v1`)**: Anand Kumar Jain et al., *15 Crop and 45 Disease and Healthy dataset (2026)* — DOI `10.17632/8fr7grr73p.1` (CC BY 4.0 wrapper; incorporates multiple upstream plant disease datasets and field captures).",
        f"- **Pakistani Citrus (`citrus_pk_v1`)**: Hafiz Tayyab Rauf, Dr. Basharat Ali Saleem et al. (2019), *An Image Dataset of Citrus Fruit and Leaves for Detection and Classification of Diseases* (v1, Sargodha) — DOI `10.1016/j.dib.2019.104340` / `10.17632/3f83gxmv57.1` (CC BY 4.0).",
        "- **Kinnow / Citrus Scope Note**: `Citrus` is the canonical crop label. While Pakistani citrus leaves from Sargodha support Kinnow live-demo scenarios, this dataset does **not** claim coverage of all global citrus cultivars or verify that every upstream citrus leaf is Kinnow.",
        "",
        "## Dataset Statistics & Splits",
        f"- **Total Clean Retained Images**: {val_report['total_images']}",
        f"- **Total Classes**: {val_report['num_classes']}",
        f"- **Split Counts**: Train={val_report['split_counts'].get('train', 0)} ({val_report['split_percentages'].get('train', 0)}%), Validation={val_report['split_counts'].get('validation', 0)} ({val_report['split_percentages'].get('validation', 0)}%), Test={val_report['split_counts'].get('test', 0)} ({val_report['split_percentages'].get('test', 0)}%)",
        f"- **Deduplication**: {quality.get('exact_duplicates_removed', 0)} exact pixel duplicates removed, {quality.get('exact_label_conflicts_quarantined', 0)} exact conflicts quarantined, {quality.get('near_duplicate_same_class_pairs_grouped', 0)} near-duplicate pairs grouped, {quality.get('near_duplicate_conflict_images_quarantined', 0)} near-dup conflict images quarantined.",
        "",
        "| Class | Train | Validation | Test | Total |",
        "| :--- | ---: | ---: | ---: | ---: |",
    ]
    for r in split_rows:
        lines.append(f"| `{r['class_name']}` | {r['train']} | {r['validation']} | {r['test']} | {r['total']} |")

    lines.extend([
        "",
        "## Limitations",
        "- Upstream disease annotations were inspected via class contact sheets; independent expert re-verification of every single image was not conducted.",
        "- Unknown upstream offline augmentations or same-plant photos without visual similarity cannot be 100% eliminated, though pHash + filename grouping substantially mitigates split leakage.",
        "- Keep dataset **Private** until third-party upstream redistribution rights inside `multi15_v1` are fully confirmed.",
    ])
    return "\n".join(lines) + "\n"


def package_for_kaggle(
    cfg: Dict[str, Any],
    run_dir: Path,
    validation_report_path: Path,
    quality_summary_path: Path,
    source_inventory_path: Path,
) -> Path:
    val_report = json.loads(validation_report_path.read_text(encoding="utf-8"))
    if not val_report.get("passed"):
        raise RuntimeError(f"Refusing to package unvalidated run. Errors: {val_report.get('errors')}")

    quality = json.loads(quality_summary_path.read_text(encoding="utf-8"))
    source_inv = json.loads(source_inventory_path.read_text(encoding="utf-8")) if source_inventory_path.exists() else {}

    out_rel = cfg.get("kaggle_upload_dir", "data/kaggle_upload")
    out_dir = PIPELINE_DIR / out_rel
    staging = PIPELINE_DIR / "data" / f".staging_{Path(out_rel).name}"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True, exist_ok=True)

    # 1. Create images.zip atomically with ZIP_STORED (JPEGs are already compressed) + ZIP64 support
    dataset_root = run_dir / "dataset"
    zip_path = staging / "images.zip"
    tmp_zip = staging / "images.zip.tmp"

    with open(run_dir / "manifest.csv", "r", encoding="utf-8") as f:
        manifest_rows = list(csv.DictReader(f))
    expected_members = {r["relative_path"]: r["export_sha256"] for r in manifest_rows}

    print(f"📦 Creating {zip_path.name} ({len(expected_members)} images)...")
    with zipfile.ZipFile(tmp_zip, "w", compression=zipfile.ZIP_STORED, allowZip64=True) as zf:
        for rel in sorted(expected_members.keys()):
            check_safe_relpath(rel)
            zf.write(dataset_root / rel, arcname=rel)
    os.replace(tmp_zip, zip_path)

    # Verify CRC and exact members from archive
    with zipfile.ZipFile(zip_path, "r") as zf:
        bad = zf.testzip()
        if bad is not None:
            raise RuntimeError(f"CRC check failed inside images.zip on member: {bad}")
        members = set(zf.namelist())
        if members != set(expected_members.keys()):
            raise RuntimeError(f"images.zip member mismatch: expected {len(expected_members)}, got {len(members)}")

    # 2. Copy validated metadata files cleanly (no private paths or secrets)
    for fname in ("manifest.csv", "class_names.json", "class_to_index.json", "split_summary.csv"):
        shutil.copy2(run_dir / fname, staging / fname)
    shutil.copy2(validation_report_path, staging / "validation_report.json")

    with open(run_dir / "split_summary.csv", "r", encoding="utf-8") as f:
        split_rows = list(csv.DictReader(f))

    (staging / "ATTRIBUTION.md").write_text(build_attribution_md(cfg, source_inv), encoding="utf-8")
    (staging / "dataset_card.md").write_text(
        build_dataset_card_md(cfg, quality, val_report, split_rows), encoding="utf-8"
    )

    # Write dataset-metadata.json without inventing credentials; preserve username from config if provided
    username = (cfg.get("kaggle_username") or "").strip() or "YOUR_KAGGLE_USERNAME"
    slug = cfg.get("kaggle_dataset_slug", "five-crop-leaf-disease-classification")
    meta = {
        "title": cfg.get("kaggle_dataset_title", "Five Crop Leaf Disease Classification"),
        "id": f"{username}/{slug}",
        "licenses": [{"name": "CC-BY-4.0"}],
    }
    atomic_write_json(staging / "dataset-metadata.json", meta)

    # 3. Compute checksums.sha256 over all payload files (excluding itself)
    checksum_lines: List[str] = []
    for p in sorted(staging.iterdir(), key=lambda x: x.name):
        if p.is_file() and p.name != "checksums.sha256":
            sha = compute_sha256_file(p)
            checksum_lines.append(f"{sha}  {p.name}")
    (staging / "checksums.sha256").write_text("\n".join(checksum_lines) + "\n", encoding="utf-8")

    # Promote atomically
    if out_dir.exists():
        shutil.rmtree(out_dir)
    os.replace(staging, out_dir)

    total_bytes = sum(p.stat().st_size for p in out_dir.iterdir() if p.is_file())
    print(f"✅ Packaged validated Kaggle deliverables to: {out_dir} ({total_bytes / (1024*1024):.1f} MB)")
    return out_dir


def main() -> int:
    parser = argparse.ArgumentParser(description="Phase G/H: Package validated dataset for Kaggle.")
    parser.add_argument("--config", type=Path, default=PIPELINE_DIR / "config" / "pipeline.json", help="Path to pipeline.json")
    parser.add_argument("--run-dir", type=Path, default=None, help="Validated run directory")
    parser.add_argument("--upload", action="store_true", help="Execute private Kaggle upload ONLY when explicitly approved")
    args = parser.parse_args()

    cfg = load_config(args.config)
    reports_dir = PIPELINE_DIR / cfg.get("reports_subdir", "reports")
    run_dir = args.run_dir
    if run_dir is None:
        latest_p = reports_dir / "latest_run.json"
        if not latest_p.exists():
            raise FileNotFoundError(f"No latest_run.json found in {reports_dir}; run build_dataset.py and validate_dataset.py first.")
        run_dir = Path(json.loads(latest_p.read_text(encoding="utf-8"))["run_dir"])

    out_dir = package_for_kaggle(
        cfg,
        run_dir=run_dir,
        validation_report_path=reports_dir / "validation_report.json",
        quality_summary_path=reports_dir / "quality_summary.json",
        source_inventory_path=PIPELINE_DIR / "reports" / "source_inventory.json",
    )

    if args.upload:
        username = (cfg.get("kaggle_username") or "").strip()
        if not username or username == "YOUR_KAGGLE_USERNAME":
            print("⚠️ Upload aborted: set confirmed kaggle_username in config/pipeline.json first.")
            return 2
        kaggle_json = Path.home() / ".kaggle" / "kaggle.json"
        access_tok = Path.home() / ".kaggle" / "access_token"
        if not kaggle_json.exists() and not access_tok.exists():
            print("⚠️ Upload aborted: Kaggle API credentials (~/.kaggle/kaggle.json or access_token) not configured.")
            return 2
        # Private by default (no --public)
        cmd = ["kaggle", "datasets", "create", "-p", str(out_dir), "-t", "-r", "skip"]
        print("🚀 Running private Kaggle upload:", " ".join(cmd))
        res = subprocess.run(cmd, check=False)
        return res.returncode

    print("ℹ️ Local packaging complete (status: READY_FOR_UPLOAD — private by default, pending rights review/credentials).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
