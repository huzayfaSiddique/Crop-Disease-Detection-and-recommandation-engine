"""
Synthetic test suite covering Phase A-G safety, cleaning, deduplication,
grouping, split leakage, and packaging validation gates.
"""
import csv
import json
import sys
import zipfile
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

PIPELINE_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = PIPELINE_DIR / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from acquire import safe_extract_zip
from build_dataset import build_dataset
from common import check_safe_relpath
from package_kaggle import package_for_kaggle
from validate_dataset import validate_run


def _save_synthetic_leaf(path: Path, color: tuple, seed_offset: int, size=(128, 128), fmt="JPEG"):
    path.parent.mkdir(parents=True, exist_ok=True)
    im = Image.new("RGB", size, color=color)
    draw = ImageDraw.Draw(im)
    # Draw distinct deterministic leaf patterns so pHash differs cleanly across independent groups
    x0 = 10 + (seed_offset * 17) % 60
    y0 = 10 + (seed_offset * 29) % 60
    draw.rectangle([x0, y0, x0 + 35, y0 + 25], fill=((color[0] + 90) % 255, (color[1] + 40) % 255, 20))
    draw.line([0, (seed_offset * 13) % size[1], size[0], (seed_offset * 23) % size[1]], fill=(255, 255, 255), width=3)
    draw.ellipse([((seed_offset * 31) % 70), ((seed_offset * 11) % 70), 110, 110], outline=(10, 10, 10), width=2)
    im.save(path, format=fmt)


@pytest.fixture
def synthetic_env(tmp_path, monkeypatch):
    # Redirect PIPELINE_DIR in scripts to tmp_path/pipe so real pipeline files stay untouched
    pipe_dir = tmp_path / "pipe"
    (pipe_dir / "reports").mkdir(parents=True)
    (pipe_dir / "data" / "runs").mkdir(parents=True)
    (pipe_dir / "config").mkdir(parents=True)

    import build_dataset as bd
    import validate_dataset as vd
    import package_kaggle as pk
    monkeypatch.setattr(bd, "PIPELINE_DIR", pipe_dir)
    monkeypatch.setattr(vd, "PIPELINE_DIR", pipe_dir)
    monkeypatch.setattr(pk, "PIPELINE_DIR", pipe_dir)

    m15_root = tmp_path / "raw_multi15"
    cpk_root = tmp_path / "raw_citrus"

    # Build 5 crops (healthy + disease each) with 5 distinct images per class
    crops_diseases = [
        (m15_root, "Tomato/Tomato___healthy", "Tomato", "Healthy", "leaf", "include", "ok", (30, 150, 40)),
        (m15_root, "Tomato/Tomato___Early_blight", "Tomato", "Early_Blight", "leaf", "include", "ok", (120, 90, 30)),
        (m15_root, "Potato/Potato___healthy", "Potato", "Healthy", "leaf", "include", "ok", (40, 160, 50)),
        (m15_root, "Potato/Potato___Late_blight", "Potato", "Late_Blight", "leaf", "include", "ok", (90, 70, 40)),
        (m15_root, "Wheat/Wheat___healthy", "Wheat", "Healthy", "leaf", "include", "ok", (60, 170, 40)),
        (m15_root, "Wheat/Wheat___Brown_rust", "Wheat", "Brown_Rust", "leaf", "include", "ok", (150, 80, 20)),
        (m15_root, "Chilli/Chilli___healthy", "Chilli", "Healthy", "leaf", "include", "ok", (20, 140, 60)),
        (m15_root, "Chilli/Chilli___Leaf_curl", "Chilli", "Leaf_Curl", "leaf", "include", "ok", (110, 120, 30)),
        (m15_root, "Rice/Rice___Blast", "Rice", "Blast", "leaf", "exclude", "disallowed_crop", (80, 80, 80)),
        (cpk_root, "Citrus/Leaves/healthy", "Citrus", "Healthy", "leaf", "include", "ok", (35, 130, 55)),
        (cpk_root, "Citrus/Leaves/canker", "Citrus", "Canker", "leaf", "include", "ok", (140, 110, 35)),
        (cpk_root, "Citrus/Leaves/Citrus Canker", "Citrus", "Canker", "leaf", "include", "synonym_merge", (145, 115, 35)),
        (cpk_root, "Citrus/Fruits/Canker", "Citrus", "Canker", "fruit", "exclude", "fruit_excluded", (200, 120, 20)),
    ]

    mapping_rows = []
    seed_counter = 1
    for root, rel_p, crop, dis, organ, dec, reason, base_rgb in crops_diseases:
        folder = root / rel_p
        for i in range(5):
            _save_synthetic_leaf(folder / f"img_{i}.jpg", base_rgb, seed_counter)
            seed_counter += 1
        mapping_rows.append({
            "source_id": "multi15_v1" if root == m15_root else "citrus_pk_v1",
            "raw_class_path": rel_p,
            "crop": crop,
            "disease": dis,
            "organ": organ,
            "decision": dec,
            "reason": reason,
        })

    # Inject edge cases:
    # 1. Exact duplicate within same class (Tomato Healthy)
    _save_synthetic_leaf(m15_root / "Tomato/Tomato___healthy/img_0_dup.png", (30, 150, 40), 1, fmt="PNG")
    #Wait: img_0 was saved with seed_counter=1 as JPEG -> re-saving exact same pixels via copy
    import shutil
    shutil.copy2(m15_root / "Tomato/Tomato___healthy/img_0.jpg", m15_root / "Tomato/Tomato___healthy/img_0_exact_dup.jpg")

    # 2. Conflicting-label exact duplicate (same image in Potato Healthy AND Potato Late Blight)
    _save_synthetic_leaf(m15_root / "Potato/Potato___healthy/conflict.jpg", (210, 10, 210), 999)
    shutil.copy2(m15_root / "Potato/Potato___healthy/conflict.jpg", m15_root / "Potato/Potato___Late_blight/conflict.jpg")

    # 3. Near-duplicate pair within same class (Wheat Healthy) -> flipped copy with slight brightness change
    with Image.open(m15_root / "Wheat/Wheat___healthy/img_0.jpg") as im:
        im_mod = im.copy()
        im_mod.putpixel((2, 2), (250, 250, 250))
        im_mod.save(m15_root / "Wheat/Wheat___healthy/img_0_aug1.jpg")

    # 4. Corrupted image and tiny image
    (m15_root / "Chilli/Chilli___healthy/corrupt.jpg").write_bytes(b"not a real jpeg file")
    _save_synthetic_leaf(m15_root / "Chilli/Chilli___healthy/tiny.jpg", (20, 140, 60), 500, size=(32, 32))

    mapping_path = pipe_dir / "config" / "label_mapping.csv"
    with open(mapping_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["source_id", "raw_class_path", "crop", "disease", "organ", "decision", "reason"])
        w.writeheader()
        w.writerows(mapping_rows)

    cfg = {
        "seed": 42,
        "split_ratios": {"train": 0.70, "validation": 0.15, "test": 0.15},
        "allowed_crops": ["Tomato", "Potato", "Wheat", "Citrus", "Chilli"],
        "leaf_only": True,
        "min_independent_groups_per_class": 3,
        "min_side_px": 64,
        "max_image_pixels": 50_000_000,
        "phash_hamming_threshold": 5,
        "split_deviation_warn_pp": 20.0,
        "jpeg_quality": 95,
        "kaggle_dataset_title": "Five Crop Leaf Disease Classification",
        "kaggle_dataset_slug": "five-crop-leaf-disease-classification",
        "sources": {
            "multi15_v1": {
                "source_id": "multi15_v1",
                "name": "Multi15",
                "authors": "Test",
                "url": "https://example.org/m15",
                "doi": "10.0000/m15",
                "local_extracted_path": str(m15_root),
                "license_short": "CC BY 4.0",
                "license_url": "https://creativecommons.org/licenses/by/4.0/",
            },
            "citrus_pk_v1": {
                "source_id": "citrus_pk_v1",
                "name": "CitrusPK",
                "authors": "Test",
                "url": "https://example.org/cpk",
                "doi": "10.0000/cpk",
                "local_extracted_path": str(cpk_root),
                "license_short": "CC BY 4.0",
                "license_url": "https://creativecommons.org/licenses/by/4.0/",
            },
        },
    }
    return cfg, mapping_path, pipe_dir


def test_path_traversal_rejection(tmp_path):
    with pytest.raises(ValueError):
        check_safe_relpath("../../etc/passwd")
    with pytest.raises(ValueError):
        check_safe_relpath("/abs/path.jpg")

    bad_zip = tmp_path / "evil.zip"
    with zipfile.ZipFile(bad_zip, "w") as zf:
        zf.writestr("../escape.txt", "boom")
    with pytest.raises(ValueError):
        safe_extract_zip(bad_zip, tmp_path / "out")


def test_end_to_end_synthetic_cleaning_dedup_splits_and_packaging(synthetic_env):
    cfg, mapping_path, pipe_dir = synthetic_env

    run1 = build_dataset(cfg, mapping_path, run_id="test_run_1")
    report = validate_run(cfg, run1, mapping_path)
    assert report["passed"] is True, f"Validation failed: {report['errors']}"

    manifest = list(csv.DictReader(open(run1 / "manifest.csv", encoding="utf-8")))
    classes = json.loads((run1 / "class_names.json").read_text(encoding="utf-8"))

    # Crop exclusion & fruit exclusion
    assert not any(c.startswith("Rice___") for c in classes)
    assert not any("Fruits" in r["source_relative_path"] for r in manifest)

    # Healthy label separation & synonym merge (Citrus Canker + canker merged into Citrus___Canker)
    assert "Citrus___Healthy" in classes
    assert "Tomato___Healthy" in classes
    assert "Citrus___Canker" in classes
    canker_count = sum(1 for r in manifest if r["class_name"] == "Citrus___Canker")
    assert canker_count == 10

    # Conflicting-label duplicate quarantined (neither copy in manifest)
    assert not any("conflict.jpg" in r["source_relative_path"] for r in manifest)

    # Corrupted & tiny excluded
    assert not any("corrupt.jpg" in r["source_relative_path"] for r in manifest)
    assert not any("tiny.jpg" in r["source_relative_path"] for r in manifest)

    # Exact duplicate removed (only 1 copy of img_0 in Tomato___Healthy)
    tomato_h = [r for r in manifest if r["class_name"] == "Tomato___Healthy"]
    assert len(tomato_h) == 5

    # Near-duplicate group separation (img_0 and img_0_aug1 stay in same split if both kept)
    wheat_h = [r for r in manifest if r["class_name"] == "Wheat___Healthy"]
    img0_splits = {r["split"] for r in wheat_h if "img_0" in r["source_relative_path"]}
    assert len(img0_splits) == 1

    # Deterministic rerun produces identical manifest ordering and split assignments
    run2 = build_dataset(cfg, mapping_path, run_id="test_run_2")
    manifest2 = list(csv.DictReader(open(run2 / "manifest.csv", encoding="utf-8")))
    assert [(r["relative_path"], r["split"], r["group_id"]) for r in manifest] == [
        (r["relative_path"], r["split"], r["group_id"]) for r in manifest2
    ]

    # Phase G packaging & CRC verification
    val_report_path = pipe_dir / "reports" / "validation_report.json"
    val_report_path.write_text(json.dumps(report), encoding="utf-8")
    pkg_dir = package_for_kaggle(
        cfg,
        run_dir=run1,
        validation_report_path=val_report_path,
        quality_summary_path=pipe_dir / "reports" / "quality_summary.json",
        source_inventory_path=pipe_dir / "reports" / "source_inventory.json",
    )
    assert (pkg_dir / "images.zip").exists()
    assert (pkg_dir / "checksums.sha256").exists()
    assert (pkg_dir / "ATTRIBUTION.md").exists()
    assert (pkg_dir / "dataset_card.md").exists()


def test_v2_ood_class_supported(synthetic_env):
    cfg, mapping_path, pipe_dir = synthetic_env
    ood_root = pipe_dir.parent / "raw_ood"
    for i in range(5):
        _save_synthetic_leaf(ood_root / "objects" / f"obj_{i}.jpg", (10, 10, 200), 700 + i)

    cfg["ood_class_name"] = "Out_of_Scope___Non_Leaf_or_Unsupported"
    cfg["kaggle_upload_dir"] = "data/kaggle_upload_v2"
    cfg["reports_subdir"] = "reports/v2_ood"
    cfg["sources"]["ood_pool_v2"] = {
        "source_id": "ood_pool_v2",
        "name": "OOD",
        "authors": "Test",
        "url": "https://example.org/ood",
        "doi": "N/A",
        "local_extracted_path": str(ood_root),
        "license_short": "CC BY 4.0",
        "license_url": "https://creativecommons.org/licenses/by/4.0/",
    }

    rows = list(csv.DictReader(open(mapping_path, encoding="utf-8")))
    rows.append({
        "source_id": "ood_pool_v2",
        "raw_class_path": "objects",
        "crop": "Out_of_Scope",
        "disease": "Non_Leaf_or_Unsupported",
        "organ": "non_leaf_or_unsupported",
        "decision": "include",
        "reason": "synthetic ood test",
    })
    v2_map = pipe_dir / "config" / "label_mapping_v2.csv"
    with open(v2_map, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["source_id", "raw_class_path", "crop", "disease", "organ", "decision", "reason"])
        w.writeheader()
        w.writerows(rows)

    run_v2 = build_dataset(cfg, v2_map, run_id="test_v2_ood")
    report = validate_run(cfg, run_v2, v2_map)
    assert report["passed"] is True, f"v2 OOD validation failed: {report['errors']}"
    classes = json.loads((run_v2 / "class_names.json").read_text(encoding="utf-8"))
    assert "Out_of_Scope___Non_Leaf_or_Unsupported" in classes

