"""
Phase D & E: Clean images, strip EXIF, deduplicate globally via SHA-256 and 64-bit pHash,
quarantine conflicting labels, group siblings/near-duplicates via Union-Find,
and construct leakage-aware 70/15/15 stratified group splits.
"""
import argparse
import csv
import hashlib
import io
import json
import os
import random
import re
import shutil
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import imagehash
from PIL import Image, ImageFile, ImageOps

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from common import (
    PIPELINE_DIR,
    atomic_write_json,
    compute_sha256_file,
    list_files_deterministic,
    load_config,
    make_run_id,
)

# Never silently accept truncated images
ImageFile.LOAD_TRUNCATED_IMAGES = False

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}
AUG_MARKER_RE = re.compile(r"(_aug\d*|_flip\w*|_rot\d*|_bright\w*|_contrast\w*|_zoom\w*|_crop\w*|_shift\w*|_noise\w*|copy\d*)$", re.IGNORECASE)


@dataclass
class CandidateImage:
    idx: int
    source_id: str
    raw_class_path: str
    source_relative_path: str
    abs_path: Path
    crop: str
    disease: str
    class_name: str
    original_split: str
    original_sha256: str
    pixel_sha256: str
    width: int
    height: int
    phash_hex: str
    phash_int: int
    exp_phash_int: int
    is_augmented_name: bool
    base_stem_group: Optional[str]


class UnionFind:
    def __init__(self, n: int):
        self.parent = list(range(n))
        self.rank = [0] * n

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return
        if self.rank[ra] < self.rank[rb]:
            ra, rb = rb, ra
        self.parent[rb] = ra
        if self.rank[ra] == self.rank[rb]:
            self.rank[ra] += 1


def infer_base_stem_group(source_id: str, class_name: str, filename: str) -> Tuple[bool, Optional[str]]:
    """
    Conservatively infer whether a filename looks like an offline augmentation
    or shares a documented PlantVillage UUID prefix before '___'.
    """
    stem = Path(filename).stem
    is_aug = bool(AUG_MARKER_RE.search(stem))
    if is_aug:
        cleaned = AUG_MARKER_RE.sub("", stem)
        return True, f"{source_id}:{class_name}:{cleaned}"
    # PlantVillage naming often uses '<uuid>___<camera_tag>'
    if "___" in stem:
        prefix = stem.split("___", 1)[0]
        if len(prefix) >= 8:
            return False, f"pv:{class_name}:{prefix}"
    return False, None


def phash_bands(h: int, num_bands: int = 6) -> List[Tuple[int, int]]:
    """
    Partition 64-bit integer hash into 6 bands (widths 11,11,11,11,10,10).
    By Pigeonhole Principle, any two hashes with Hamming distance <= 5
    are guaranteed to share at least one identical band.
    """
    widths = [11, 11, 11, 11, 10, 10]
    bands: List[Tuple[int, int]] = []
    shift = 0
    for b_idx, w in enumerate(widths):
        mask = (1 << w) - 1
        bands.append((b_idx, (h >> shift) & mask))
        shift += w
    return bands


def decode_and_hash_image(
    img_path: Path, min_side_px: int, max_pixels: int, jpeg_quality: int = 95
) -> Tuple[Optional[Tuple[int, int, str, int, str, int]], Optional[str]]:
    """
    Strictly decode image, apply EXIF orientation, convert to RGB, validate size,
    and compute pixel SHA-256 plus raw and clean-JPEG 64-bit pHashes.
    """
    Image.MAX_IMAGE_PIXELS = max_pixels
    try:
        with Image.open(img_path) as im:
            im.load()
            im = ImageOps.exif_transpose(im)
            im = im.convert("RGB")
            w, h = im.size
            if min(w, h) < min_side_px:
                return None, f"below_min_side_px:{w}x{h}<{min_side_px}"
            pixel_bytes = f"{w}x{h}:".encode("ascii") + im.tobytes()
            pixel_sha = hashlib.sha256(pixel_bytes).hexdigest()
            ph = imagehash.phash(im, hash_size=8)
            ph_hex = str(ph)
            ph_int = int(ph_hex, 16)

            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=jpeg_quality, optimize=True)
            buf.seek(0)
            with Image.open(buf) as im_jpg:
                exp_ph_int = int(str(imagehash.phash(im_jpg, hash_size=8)), 16)

            return (w, h, pixel_sha, ph_int, ph_hex, exp_ph_int), None
    except Exception as exc:
        return None, f"decode_error:{type(exc).__name__}:{str(exc)[:120]}"


def load_label_mapping(mapping_path: Path) -> List[Dict[str, str]]:
    with open(mapping_path, "r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    required = {"source_id", "raw_class_path", "crop", "disease", "organ", "decision", "reason"}
    if not rows or not required.issubset(set(rows[0].keys())):
        raise ValueError(f"Invalid label_mapping.csv schema in {mapping_path}")
    return rows


def choose_representative(cands: List[CandidateImage]) -> CandidateImage:
    """Prefer non-augmented filename, higher pixel area, earlier source/path."""
    return min(
        cands,
        key=lambda c: (
            1 if c.is_augmented_name else 0,
            -(c.width * c.height),
            c.source_id,
            c.source_relative_path,
        ),
    )


def assign_class_groups_to_splits(
    groups: List[Tuple[str, List[CandidateImage]]],
    ratios: Dict[str, float],
    seed: int,
) -> Dict[str, str]:
    """
    Deterministically assign single-class groups to train/validation/test splits
    to match target image ratios while guaranteeing >= 1 group per split and never breaking groups.
    """
    if len(groups) < 3:
        raise ValueError(f"Need at least 3 independent groups to populate train/val/test, got {len(groups)}")

    rng = random.Random(seed)
    ordered = sorted(groups, key=lambda g: g[0])
    rng.shuffle(ordered)
    # Sort descending by group size for balanced bin packing after initial seeding
    split_names = ["train", "validation", "test"]
    total_imgs = sum(len(imgs) for _, imgs in ordered)
    targets = {s: ratios[s] * total_imgs for s in split_names}
    counts = {s: 0 for s in split_names}
    assignment: Dict[str, str] = {}

    # First ensure every split gets at least 1 group (give smaller groups to val/test first if needed)
    by_size_asc = sorted(ordered, key=lambda g: (len(g[1]), g[0]))
    assigned_gids: Set[str] = set()
    for sp in ("test", "validation", "train"):
        gid, imgs = by_size_asc.pop(0)
        assignment[gid] = sp
        counts[sp] += len(imgs)
        assigned_gids.add(gid)

    remaining = [g for g in ordered if g[0] not in assigned_gids]
    remaining.sort(key=lambda g: (-len(g[1]), g[0]))

    for gid, imgs in remaining:
        # Pick split with largest proportional deficit (target - current) / max(target, 1)
        best_split = max(
            split_names,
            key=lambda s: ((targets[s] - counts[s]) / max(targets[s], 1.0), -counts[s], s),
        )
        assignment[gid] = best_split
        counts[best_split] += len(imgs)

    return assignment


def export_clean_jpeg(src_path: Path, dst_path: Path, jpeg_quality: int) -> Tuple[str, int, int]:
    """Re-encode cleanly as RGB JPEG without EXIF/GPS metadata, preserving dimensions."""
    with Image.open(src_path) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        w, h = im.size
        dst_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = dst_path.with_suffix(".tmp.jpg")
        im.save(tmp, format="JPEG", quality=jpeg_quality, optimize=True)
    os.replace(tmp, dst_path)
    export_sha = compute_sha256_file(dst_path)
    return export_sha, w, h


def build_dataset(
    cfg: Dict[str, Any],
    mapping_path: Path,
    run_id: Optional[str] = None,
    min_groups_override: Optional[int] = None,
    reports_dir_override: Optional[Path] = None,
) -> Path:
    seed = int(cfg["seed"])
    min_side_px = int(cfg["min_side_px"])
    max_pixels = int(cfg.get("max_image_pixels", 50_000_000))
    hamming_thresh = int(cfg["phash_hamming_threshold"])
    min_groups = int(min_groups_override if min_groups_override is not None else cfg["min_independent_groups_per_class"])
    allowed_crops = set(cfg["allowed_crops"])
    ood_class_name: Optional[str] = cfg.get("ood_class_name")
    jpeg_quality = int(cfg.get("jpeg_quality", 95))

    mapping_rows = load_label_mapping(mapping_path)
    rid = run_id or make_run_id()
    run_dir = PIPELINE_DIR / "data" / "runs" / rid
    staging_dir = PIPELINE_DIR / "data" / "runs" / f".staging_{rid}"
    if staging_dir.exists():
        shutil.rmtree(staging_dir)
    staging_dir.mkdir(parents=True, exist_ok=True)

    reports_dir = reports_dir_override or (PIPELINE_DIR / cfg.get("reports_subdir", "reports"))
    reports_dir.mkdir(parents=True, exist_ok=True)

    excluded_rows: List[Dict[str, Any]] = []
    duplicate_pair_rows: List[Dict[str, Any]] = []
    duplicate_prov_rows: List[Dict[str, Any]] = []
    raw_class_counts: Dict[str, int] = defaultdict(int)
    candidates: List[CandidateImage] = []

    print(f"🔎 Phase D: Decoding & hashing candidate images (run_id={rid})...")
    for m_row in sorted(mapping_rows, key=lambda r: (r["source_id"], r["raw_class_path"])):
        sid = m_row["source_id"]
        rel_dir = m_row["raw_class_path"]
        crop = m_row["crop"].strip()
        disease = m_row["disease"].strip()
        organ = m_row["organ"].strip().lower()
        decision = m_row["decision"].strip().lower()
        reason = m_row["reason"].strip()

        src_root = Path(cfg["sources"][sid]["local_extracted_path"])
        target_folder = src_root / rel_dir
        files = list_files_deterministic(target_folder) if target_folder.exists() else []

        if decision != "include":
            for fp in files:
                excluded_rows.append({
                    "source_id": sid,
                    "source_relative_path": str(fp.relative_to(src_root)).replace("\\", "/"),
                    "raw_class_path": rel_dir,
                    "candidate_class": f"{crop}___{disease}" if crop and disease else "",
                    "reason": f"mapping_{decision}:{reason}",
                })
            continue

        canonical_class = f"{crop}___{disease}"
        is_ood_row = bool(ood_class_name and canonical_class == ood_class_name)
        if not is_ood_row:
            if crop not in allowed_crops:
                raise ValueError(f"Mapping includes disallowed crop '{crop}' at {sid}:{rel_dir}")
            if cfg.get("leaf_only", True) and organ != "leaf":
                raise ValueError(f"Mapping includes non-leaf organ '{organ}' at {sid}:{rel_dir}")
        elif organ not in ("leaf", "non_leaf_or_unsupported"):
            raise ValueError(f"OOD mapping row has invalid organ '{organ}' at {sid}:{rel_dir}")
        split_hint = ""
        for part in Path(rel_dir).parts:
            if part.lower() in {"train", "training", "val", "valid", "validation", "test", "testing"}:
                split_hint = part.lower()
                break

        for fp in files:
            src_rel = str(fp.relative_to(src_root)).replace("\\", "/")
            if fp.suffix.lower() not in IMAGE_EXTS:
                excluded_rows.append({
                    "source_id": sid,
                    "source_relative_path": src_rel,
                    "raw_class_path": rel_dir,
                    "candidate_class": canonical_class,
                    "reason": f"non_image_file:{fp.suffix.lower()}",
                })
                continue

            raw_class_counts[canonical_class] += 1
            decoded, err = decode_and_hash_image(fp, min_side_px=min_side_px, max_pixels=max_pixels, jpeg_quality=jpeg_quality)
            if err is not None or decoded is None:
                excluded_rows.append({
                    "source_id": sid,
                    "source_relative_path": src_rel,
                    "raw_class_path": rel_dir,
                    "candidate_class": canonical_class,
                    "reason": err or "decode_failed",
                })
                continue

            w, h, pixel_sha, ph_int, ph_hex, exp_ph_int = decoded
            orig_sha = compute_sha256_file(fp)
            is_aug, base_stem_grp = infer_base_stem_group(sid, canonical_class, fp.name)
            candidates.append(CandidateImage(
                idx=len(candidates),
                source_id=sid,
                raw_class_path=rel_dir,
                source_relative_path=src_rel,
                abs_path=fp,
                crop=crop,
                disease=disease,
                class_name=canonical_class,
                original_split=split_hint,
                original_sha256=orig_sha,
                pixel_sha256=pixel_sha,
                width=w,
                height=h,
                phash_hex=ph_hex,
                phash_int=ph_int,
                exp_phash_int=exp_ph_int,
                is_augmented_name=is_aug,
                base_stem_group=base_stem_grp,
            ))

    print(f"   Valid decoded candidates: {len(candidates)} | Initially excluded: {len(excluded_rows)}")

    # 1. Global exact duplicate detection (by pixel_sha256 across BOTH sources)
    by_pixel: Dict[str, List[CandidateImage]] = defaultdict(list)
    for c in candidates:
        by_pixel[c.pixel_sha256].append(c)

    survivors: List[CandidateImage] = []
    exact_conflicts = 0
    exact_dups_removed = 0

    for pixel_sha in sorted(by_pixel.keys()):
        grp = by_pixel[pixel_sha]
        distinct_classes = sorted({c.class_name for c in grp})
        if len(distinct_classes) > 1:
            exact_conflicts += 1
            anchor = grp[0]
            for c in grp:
                excluded_rows.append({
                    "source_id": c.source_id,
                    "source_relative_path": c.source_relative_path,
                    "raw_class_path": c.raw_class_path,
                    "candidate_class": c.class_name,
                    "reason": f"quarantined_conflicting_exact_duplicate:{'|'.join(distinct_classes)}",
                })
                if c.idx != anchor.idx:
                    duplicate_pair_rows.append({
                        "pair_type": "exact_pixel_sha256",
                        "hamming_distance": 0,
                        "status": "quarantined_conflict",
                        "source_a": anchor.source_id,
                        "path_a": anchor.source_relative_path,
                        "class_a": anchor.class_name,
                        "source_b": c.source_id,
                        "path_b": c.source_relative_path,
                        "class_b": c.class_name,
                    })
            continue

        rep = choose_representative(grp)
        survivors.append(rep)
        for c in grp:
            duplicate_prov_rows.append({
                "representative_source_id": rep.source_id,
                "representative_path": rep.source_relative_path,
                "member_source_id": c.source_id,
                "member_path": c.source_relative_path,
                "class_name": rep.class_name,
                "pixel_sha256": pixel_sha,
                "original_sha256": c.original_sha256,
                "disposition": "kept_representative" if c.idx == rep.idx else "deduplicated_exact_pixel",
            })
            if c.idx != rep.idx:
                exact_dups_removed += 1
                excluded_rows.append({
                    "source_id": c.source_id,
                    "source_relative_path": c.source_relative_path,
                    "raw_class_path": c.raw_class_path,
                    "candidate_class": c.class_name,
                    "reason": f"exact_pixel_duplicate_of:{rep.source_id}/{rep.source_relative_path}",
                })
                duplicate_pair_rows.append({
                    "pair_type": "exact_pixel_sha256",
                    "hamming_distance": 0,
                    "status": "deduplicated_same_class",
                    "source_a": rep.source_id,
                    "path_a": rep.source_relative_path,
                    "class_a": rep.class_name,
                    "source_b": c.source_id,
                    "path_b": c.source_relative_path,
                    "class_b": c.class_name,
                })

    print(f"   Exact deduplication: kept {len(survivors)}, removed {exact_dups_removed} duplicates, quarantined {exact_conflicts} conflict groups")

    # 2. Indexed 64-bit pHash near-duplicate search (checks both raw and exported-JPEG pHash)
    for i, s in enumerate(survivors):
        s.idx = i
    band_index: Dict[Tuple[int, int], List[int]] = defaultdict(list)
    for s in survivors:
        for band_key in phash_bands(s.phash_int):
            band_index[band_key].append(s.idx)
        if s.exp_phash_int != s.phash_int:
            for band_key in phash_bands(s.exp_phash_int):
                band_index[band_key].append(s.idx)

    uf = UnionFind(len(survivors))
    checked_pairs: Set[Tuple[int, int]] = set()
    near_dup_same_pairs = 0
    near_dup_conflict_indices: Set[int] = set()
    near_dup_conflict_reasons: Dict[int, str] = {}

    for s in survivors:
        cand_ids: Set[int] = set()
        for band_key in phash_bands(s.phash_int):
            for other_id in band_index[band_key]:
                if other_id > s.idx:
                    cand_ids.add(other_id)
        if s.exp_phash_int != s.phash_int:
            for band_key in phash_bands(s.exp_phash_int):
                for other_id in band_index[band_key]:
                    if other_id > s.idx:
                        cand_ids.add(other_id)
        for j in sorted(cand_ids):
            if (s.idx, j) in checked_pairs:
                continue
            checked_pairs.add((s.idx, j))
            other = survivors[j]
            dist_raw = (s.phash_int ^ other.phash_int).bit_count()
            dist_exp = (s.exp_phash_int ^ other.exp_phash_int).bit_count()
            dist = min(dist_raw, dist_exp)
            if dist <= hamming_thresh:
                if s.class_name != other.class_name:
                    near_dup_conflict_indices.add(s.idx)
                    near_dup_conflict_indices.add(j)
                    msg = f"quarantined_near_dup_conflict:dist={dist}:{s.class_name}_vs_{other.class_name}"
                    near_dup_conflict_reasons[s.idx] = msg
                    near_dup_conflict_reasons[j] = msg
                    duplicate_pair_rows.append({
                        "pair_type": "phash_near_duplicate",
                        "hamming_distance": dist,
                        "status": "quarantined_conflict",
                        "source_a": s.source_id,
                        "path_a": s.source_relative_path,
                        "class_a": s.class_name,
                        "source_b": other.source_id,
                        "path_b": other.source_relative_path,
                        "class_b": other.class_name,
                    })
                else:
                    uf.union(s.idx, j)
                    near_dup_same_pairs += 1
                    duplicate_pair_rows.append({
                        "pair_type": "phash_near_duplicate",
                        "hamming_distance": dist,
                        "status": "grouped_same_class",
                        "source_a": s.source_id,
                        "path_a": s.source_relative_path,
                        "class_a": s.class_name,
                        "source_b": other.source_id,
                        "path_b": other.source_relative_path,
                        "class_b": other.class_name,
                    })

    # Also union known filename-sibling augmentations / PlantVillage UUID prefixes within same class
    stem_groups: Dict[str, List[int]] = defaultdict(list)
    for s in survivors:
        if s.idx not in near_dup_conflict_indices and s.base_stem_group:
            stem_groups[s.base_stem_group].append(s.idx)
    for g_indices in stem_groups.values():
        if len(g_indices) > 1:
            base = g_indices[0]
            for other in g_indices[1:]:
                uf.union(base, other)

    # Filter out quarantined near-duplicate conflicts and collapse exact pHash=0 augmented copies
    retained_after_conflict: List[CandidateImage] = []
    for s in survivors:
        if s.idx in near_dup_conflict_indices:
            excluded_rows.append({
                "source_id": s.source_id,
                "source_relative_path": s.source_relative_path,
                "raw_class_path": s.raw_class_path,
                "candidate_class": s.class_name,
                "reason": near_dup_conflict_reasons[s.idx],
            })
        else:
            retained_after_conflict.append(s)

    # Remove identifiable offline augmentations when an original exists in the same connected component
    # or exact same phash_int (dist=0) in the same class
    by_phash_class: Dict[Tuple[str, int], List[CandidateImage]] = defaultdict(list)
    for s in retained_after_conflict:
        by_phash_class[(s.class_name, s.phash_int)].append(s)

    final_pool: List[CandidateImage] = []
    phash0_removed = 0
    for (_, _), grp in sorted(by_phash_class.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        rep = choose_representative(grp)
        final_pool.append(rep)
        for c in grp:
            if c.idx != rep.idx:
                phash0_removed += 1
                excluded_rows.append({
                    "source_id": c.source_id,
                    "source_relative_path": c.source_relative_path,
                    "raw_class_path": c.raw_class_path,
                    "candidate_class": c.class_name,
                    "reason": f"phash_exact_duplicate_of:{rep.source_id}/{rep.source_relative_path}",
                })

    print(
        f"   Near-duplicate clustering: {near_dup_same_pairs} same-class pairs grouped, "
        f"{len(near_dup_conflict_indices)} conflicting images quarantined, {phash0_removed} pHash-0 copies removed"
    )

    # Build final group_id per survivor
    comp_members: Dict[int, List[CandidateImage]] = defaultdict(list)
    for c in final_pool:
        comp_members[uf.find(c.idx)].append(c)

    # Assign deterministic stable group_ids and check MVP class threshold
    class_to_groups: Dict[str, List[Tuple[str, List[CandidateImage]]]] = defaultdict(list)
    for root_idx in sorted(comp_members.keys()):
        members = sorted(comp_members[root_idx], key=lambda c: (c.source_id, c.source_relative_path))
        cls_set = {m.class_name for m in members}
        if len(cls_set) != 1:
            # Transitive conflict quarantine
            for m in members:
                excluded_rows.append({
                    "source_id": m.source_id,
                    "source_relative_path": m.source_relative_path,
                    "raw_class_path": m.raw_class_path,
                    "candidate_class": m.class_name,
                    "reason": "quarantined_transitive_component_conflict",
                })
            continue
        cls_name = members[0].class_name
        gid = f"grp_{hashlib.sha1(f'{cls_name}:{members[0].pixel_sha256}'.encode()).hexdigest()[:12]}"
        class_to_groups[cls_name].append((gid, members))

    # Apply MVP minimum independent group threshold
    included_classes: List[str] = []
    class_count_rows: List[Dict[str, Any]] = []
    for cls_name in sorted(set(raw_class_counts.keys()) | set(class_to_groups.keys())):
        groups_for_cls = class_to_groups.get(cls_name, [])
        n_groups = len(groups_for_cls)
        n_imgs = sum(len(m) for _, m in groups_for_cls)
        raw_n = raw_class_counts.get(cls_name, 0)

        if n_groups >= min_groups:
            included_classes.append(cls_name)
            status_str = "included"
        else:
            status_str = f"excluded_below_min_groups({n_groups}<{min_groups})"
            for _, members in groups_for_cls:
                for m in members:
                    excluded_rows.append({
                        "source_id": m.source_id,
                        "source_relative_path": m.source_relative_path,
                        "raw_class_path": m.raw_class_path,
                        "candidate_class": cls_name,
                        "reason": status_str,
                    })

        class_count_rows.append({
            "class_name": cls_name,
            "raw_mapped_images": raw_n,
            "clean_images_before_threshold": n_imgs,
            "independent_groups": n_groups,
            "final_included_images": n_imgs if status_str == "included" else 0,
            "status": status_str,
        })

    # Verify all 5 crops have healthy + at least 1 disease class (and OOD class if configured)
    crop_health_ok: Dict[str, bool] = {c: False for c in allowed_crops}
    crop_disease_ok: Dict[str, bool] = {c: False for c in allowed_crops}
    ood_included = False
    for cls_name in included_classes:
        if ood_class_name and cls_name == ood_class_name:
            ood_included = True
            continue
        crop, disease = cls_name.split("___", 1)
        if disease.lower() == "healthy":
            crop_health_ok[crop] = True
        else:
            crop_disease_ok[crop] = True

    missing_gaps = [
        c for c in sorted(allowed_crops) if not (crop_health_ok[c] and crop_disease_ok[c])
    ]
    if ood_class_name and not ood_included:
        missing_gaps.append(ood_class_name)
    if missing_gaps:
        # Write diagnostic reports before failing cleanly
        _write_build_reports(
            reports_dir, excluded_rows, duplicate_pair_rows, duplicate_prov_rows, class_count_rows,
            {"run_id": rid, "status": "FAILED_CROP_COVERAGE", "missing_gaps": missing_gaps},
        )
        shutil.rmtree(staging_dir, ignore_errors=True)
        raise RuntimeError(
            f"Crop coverage gate failed for crops {missing_gaps}: "
            f"health={crop_health_ok}, disease={crop_disease_ok}"
        )

    # Phase E: Leakage-aware 70 / 15 / 15 Stratified Group Splits
    print("🔀 Phase E: Assigning leakage-aware stratified group splits (70/15/15)...")
    sorted_classes = sorted(included_classes)
    class_to_index = {c: i for i, c in enumerate(sorted_classes)}

    dataset_root = staging_dir / "dataset"
    for sp in ("train", "validation", "test"):
        for c in sorted_classes:
            (dataset_root / sp / c).mkdir(parents=True, exist_ok=True)

    manifest_rows: List[Dict[str, Any]] = []
    split_totals = {"train": 0, "validation": 0, "test": 0}
    source_split_counts: Dict[Tuple[str, str, str], int] = defaultdict(int)

    for cls_name in sorted_classes:
        groups_for_cls = class_to_groups[cls_name]
        grp_assign = assign_class_groups_to_splits(groups_for_cls, cfg["split_ratios"], seed=seed)
        crop, disease = cls_name.split("___", 1)
        cls_idx = class_to_index[cls_name]

        for gid, members in groups_for_cls:
            sp = grp_assign[gid]
            for m in members:
                out_name = f"{m.source_id}_{m.pixel_sha256}.jpg"
                rel_path = f"{sp}/{cls_name}/{out_name}"
                dst_path = dataset_root / rel_path
                # Collision guard
                if dst_path.exists():
                    raise FileExistsError(f"Duplicate export collision: {dst_path}")
                export_sha, w, h = export_clean_jpeg(m.abs_path, dst_path, jpeg_quality=jpeg_quality)

                manifest_rows.append({
                    "relative_path": rel_path,
                    "split": sp,
                    "class_name": cls_name,
                    "class_index": cls_idx,
                    "crop": crop,
                    "disease": disease,
                    "source_id": m.source_id,
                    "source_relative_path": m.source_relative_path,
                    "group_id": gid,
                    "original_sha256": m.original_sha256,
                    "pixel_sha256": m.pixel_sha256,
                    "export_sha256": export_sha,
                    "width": w,
                    "height": h,
                })
                split_totals[sp] += 1
                source_split_counts[(m.source_id, cls_name, sp)] += 1

    manifest_rows.sort(key=lambda r: (r["split"], r["class_name"], r["relative_path"]))

    with open(staging_dir / "manifest.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "relative_path", "split", "class_name", "class_index",
                "crop", "disease", "source_id", "source_relative_path",
                "group_id", "original_sha256", "pixel_sha256", "export_sha256",
                "width", "height",
            ],
        )
        writer.writeheader()
        writer.writerows(manifest_rows)

    atomic_write_json(staging_dir / "class_names.json", sorted_classes)
    atomic_write_json(staging_dir / "class_to_index.json", class_to_index)

    # Split summary table
    split_summary_rows: List[Dict[str, Any]] = []
    for cls_name in sorted_classes:
        tr = sum(1 for r in manifest_rows if r["class_name"] == cls_name and r["split"] == "train")
        va = sum(1 for r in manifest_rows if r["class_name"] == cls_name and r["split"] == "validation")
        te = sum(1 for r in manifest_rows if r["class_name"] == cls_name and r["split"] == "test")
        tot = tr + va + te
        split_summary_rows.append({
            "class_name": cls_name,
            "train": tr,
            "validation": va,
            "test": te,
            "total": tot,
            "train_pct": round(tr * 100.0 / tot, 2) if tot else 0.0,
            "validation_pct": round(va * 100.0 / tot, 2) if tot else 0.0,
            "test_pct": round(te * 100.0 / tot, 2) if tot else 0.0,
        })
    with open(staging_dir / "split_summary.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["class_name", "train", "validation", "test", "total", "train_pct", "validation_pct", "test_pct"],
        )
        writer.writeheader()
        writer.writerows(split_summary_rows)

    # Source-by-class-by-split counts
    src_split_rows = [
        {"source_id": sid, "class_name": cls, "split": sp, "count": cnt}
        for (sid, cls, sp), cnt in sorted(source_split_counts.items())
    ]
    with open(staging_dir / "source_split_counts.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["source_id", "class_name", "split", "count"])
        writer.writeheader()
        writer.writerows(src_split_rows)

    total_retained = len(manifest_rows)
    quality_summary = {
        "run_id": rid,
        "status": "BUILT_PENDING_VALIDATION",
        "seed": seed,
        "total_candidates_decoded": len(candidates),
        "total_retained": total_retained,
        "total_excluded": len(excluded_rows),
        "exact_duplicates_removed": exact_dups_removed,
        "exact_label_conflicts_quarantined": exact_conflicts,
        "near_duplicate_same_class_pairs_grouped": near_dup_same_pairs,
        "near_duplicate_conflict_images_quarantined": len(near_dup_conflict_indices),
        "phash0_copies_removed": phash0_removed,
        "num_classes": len(sorted_classes),
        "classes": sorted_classes,
        "split_counts": split_totals,
        "split_percentages": {
            sp: round(cnt * 100.0 / total_retained, 2) if total_retained else 0.0
            for sp, cnt in split_totals.items()
        },
        "limitations": [
            "Plant/session identity is not uniformly provided in upstream filenames; grouping uses exact pixel hashes, 64-bit pHash clustering (Hamming <= 5), and PlantVillage UUID/augmentation filename prefixes where identifiable.",
            "Because unknown upstream augmentation or repeated-plant captures without visual similarity cannot be guaranteed absent, near-zero leakage is reduced conservatively rather than claimed to be mathematically 100% eliminated.",
            "Disease labels rely on upstream expert/source curation and contact-sheet inspection; independent plant-pathologist re-annotation of every individual image was not performed.",
        ],
    }

    _write_build_reports(
        reports_dir, excluded_rows, duplicate_pair_rows, duplicate_prov_rows, class_count_rows, quality_summary
    )

    if run_dir.exists():
        shutil.rmtree(run_dir)
    os.replace(staging_dir, run_dir)
    atomic_write_json(reports_dir / "latest_run.json", {"run_id": rid, "run_dir": str(run_dir)})
    print(f"✅ Dataset built at: {run_dir} ({total_retained} images across {len(sorted_classes)} classes)")
    return run_dir


def _write_build_reports(
    reports_dir: Path,
    excluded_rows: List[Dict[str, Any]],
    duplicate_pair_rows: List[Dict[str, Any]],
    duplicate_prov_rows: List[Dict[str, Any]],
    class_count_rows: List[Dict[str, Any]],
    quality_summary: Dict[str, Any],
) -> None:
    with open(reports_dir / "excluded_images.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f, fieldnames=["source_id", "source_relative_path", "raw_class_path", "candidate_class", "reason"]
        )
        writer.writeheader()
        writer.writerows(excluded_rows)

    with open(reports_dir / "duplicate_pairs.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "pair_type", "hamming_distance", "status",
                "source_a", "path_a", "class_a",
                "source_b", "path_b", "class_b",
            ],
        )
        writer.writeheader()
        writer.writerows(duplicate_pair_rows)

    with open(reports_dir / "duplicate_provenance.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "representative_source_id", "representative_path",
                "member_source_id", "member_path", "class_name",
                "pixel_sha256", "original_sha256", "disposition",
            ],
        )
        writer.writeheader()
        writer.writerows(duplicate_prov_rows)

    with open(reports_dir / "class_counts_before_after.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "class_name", "raw_mapped_images", "clean_images_before_threshold",
                "independent_groups", "final_included_images", "status",
            ],
        )
        writer.writeheader()
        writer.writerows(class_count_rows)

    atomic_write_json(reports_dir / "quality_summary.json", quality_summary)


def main() -> int:
    parser = argparse.ArgumentParser(description="Phase D & E: Clean, deduplicate, and split dataset.")
    parser.add_argument("--config", type=Path, default=PIPELINE_DIR / "config" / "pipeline.json", help="Path to pipeline.json")
    parser.add_argument("--mapping", type=Path, default=PIPELINE_DIR / "config" / "label_mapping.csv", help="Path to label_mapping.csv")
    parser.add_argument("--run-id", type=str, default=None, help="Optional fixed run_id")
    parser.add_argument("--min-groups-override", type=int, default=None, help="Optional override for min_independent_groups_per_class")
    args = parser.parse_args()

    cfg = load_config(args.config)
    build_dataset(cfg, args.mapping, run_id=args.run_id, min_groups_override=args.min_groups_override)
    return 0


if __name__ == "__main__":
    sys.exit(main())
