"""
Phase A: Acquire and safely extract the fixed dataset sources.
Supports pre-downloaded local archives/directories, Mendeley public API verification,
ZIP/TAR signature & bomb protection, and deterministic source inventory reporting.
"""
import argparse
import json
import os
import shutil
import stat
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from common import (
    PIPELINE_DIR,
    atomic_write_json,
    check_safe_relpath,
    compute_sha256_file,
    list_files_deterministic,
    load_config,
)

MAX_BOMB_RATIO = 50
MAX_SINGLE_FILE_BYTES = 2 * 1024 * 1024 * 1024  # 2 GB per extracted member


def is_zip_signature(path: Path) -> bool:
    with open(path, "rb") as f:
        sig = f.read(4)
    return sig in (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")


def is_tar_signature(path: Path) -> bool:
    return tarfile.is_tarfile(path)


def fetch_mendeley_file_info(api_files_url: str) -> Optional[Dict[str, Any]]:
    try:
        req = urllib.request.Request(
            api_files_url,
            headers={"Accept": "application/json", "User-Agent": "CropTriage-DatasetPipeline/1.0"},
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            items = json.loads(resp.read().decode("utf-8"))
        if isinstance(items, list) and items:
            return items[0]
    except Exception:
        return None
    return None


def fetch_mendeley_license_info(api_metadata_url: str) -> Dict[str, Any]:
    try:
        req = urllib.request.Request(
            api_metadata_url,
            headers={"Accept": "application/json", "User-Agent": "CropTriage-DatasetPipeline/1.0"},
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            meta = json.loads(resp.read().decode("utf-8"))
        return {
            "title": meta.get("name"),
            "version": meta.get("version"),
            "doi": (meta.get("doi") or {}).get("id"),
            "publish_date": meta.get("publish_date"),
            "data_licence": meta.get("data_licence"),
            "method": meta.get("method"),
        }
    except Exception as exc:
        return {"error": str(exc)}


def download_file_stream(url: str, dest: Path, expected_size: Optional[int] = None, max_retries: int = 8) -> None:
    import time
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")

    for attempt in range(1, max_retries + 1):
        existing = tmp.stat().st_size if tmp.exists() else 0
        if expected_size is not None and existing >= expected_size:
            break

        headers = {"User-Agent": "CropTriage-DatasetPipeline/1.0"}
        if existing > 0:
            headers["Range"] = f"bytes={existing}-"

        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                status_code = getattr(resp, "status", 200)
                if status_code == 206 and existing > 0:
                    mode = "ab"
                    downloaded = existing
                    print(f"  ... resuming from {existing / (1024 * 1024):.1f} MB (attempt {attempt})", flush=True)
                else:
                    mode = "wb"
                    downloaded = 0

                last_log = downloaded
                with open(tmp, mode) as out:
                    while True:
                        chunk = resp.read(512 * 1024)
                        if not chunk:
                            break
                        out.write(chunk)
                        downloaded += len(chunk)
                        if downloaded - last_log >= 100 * 1024 * 1024:
                            mb = downloaded / (1024 * 1024)
                            if expected_size:
                                pct = downloaded * 100.0 / expected_size
                                print(f"  ... downloaded {mb:.1f} MB ({pct:.1f}%)", flush=True)
                            else:
                                print(f"  ... downloaded {mb:.1f} MB", flush=True)
                            last_log = downloaded
            break
        except Exception as exc:
            if attempt >= max_retries:
                raise
            wait_s = min(30, 3 * attempt)
            print(f"  ⚠️ Download interrupted ({exc}); retrying in {wait_s}s...", flush=True)
            time.sleep(wait_s)

    os.replace(tmp, dest)


def safe_extract_zip(archive_path: Path, dest_dir: Path) -> Dict[str, Any]:
    if not is_zip_signature(archive_path):
        raise ValueError(f"Invalid ZIP file signature: {archive_path}")

    free_bytes = shutil.disk_usage(dest_dir.parent).free
    archive_size = archive_path.stat().st_size

    staging = dest_dir.parent / f".staging_{dest_dir.name}"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True, exist_ok=True)

    extracted_files = 0
    total_uncompressed = 0
    nested_archives: List[str] = []

    try:
        with zipfile.ZipFile(archive_path, "r") as zf:
            infos = zf.infolist()
            for info in infos:
                mode = info.external_attr >> 16
                if stat.S_ISLNK(mode) or stat.S_ISFIFO(mode) or stat.S_ISCHR(mode) or stat.S_ISBLK(mode):
                    raise ValueError(f"Unsafe symlink or special file rejected in ZIP: {info.filename}")

                rel = check_safe_relpath(info.filename)
                if info.file_size > MAX_SINGLE_FILE_BYTES:
                    raise ValueError(f"ZIP member exceeds single-file safety limit: {info.filename}")
                total_uncompressed += info.file_size

            if total_uncompressed > free_bytes * 0.85:
                raise RuntimeError(
                    f"Insufficient disk space: need {total_uncompressed} bytes, available {free_bytes} bytes"
                )
            if archive_size > 0 and (total_uncompressed / archive_size) > MAX_BOMB_RATIO and total_uncompressed > 500 * 1024 * 1024:
                raise ValueError(f"Suspicious compression ratio ({total_uncompressed / archive_size:.1f}x) rejected")

            for info in infos:
                rel = check_safe_relpath(info.filename)
                target = (staging / rel).resolve()
                if not str(target).startswith(str(staging.resolve())):
                    raise ValueError(f"Resolved path escaped staging root: {info.filename}")

                if info.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                    continue

                target.parent.mkdir(parents=True, exist_ok=True)
                if target.exists():
                    continue
                with zf.open(info, "r") as src, open(target, "wb") as out:
                    shutil.copyfileobj(src, out, length=1024 * 1024)
                extracted_files += 1
                if target.suffix.lower() in (".zip", ".tar", ".gz", ".tgz"):
                    nested_archives.append(str(rel))

        # Promote non-destructively: only move into dest_dir if dest_dir has no files yet
        if dest_dir.exists() and any(dest_dir.iterdir()):
            raise FileExistsError(f"Destination already populated (refusing overwrite): {dest_dir}")
        if dest_dir.exists():
            dest_dir.rmdir()
        os.replace(staging, dest_dir)
    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        raise

    # Safely extract nested archives if needed (e.g. Citrus.zip inside Mendeley wrapper ZIP)
    for nested_rel in sorted(nested_archives):
        nested_p = dest_dir / nested_rel
        nested_target = nested_p.with_suffix("")
        if nested_p.exists() and not nested_target.exists():
            if is_zip_signature(nested_p):
                print(f"  ↳ Extracting nested archive: {nested_p.name}")
                nested_stats = safe_extract_zip(nested_p, nested_target)
                extracted_files += nested_stats["extracted_files"]
                total_uncompressed += nested_stats["total_uncompressed_bytes"]
            elif is_tar_signature(nested_p):
                print(f"  ↳ Extracting nested archive: {nested_p.name}")
                nested_stats = safe_extract_tar(nested_p, nested_target)
                extracted_files += nested_stats["extracted_files"]
                total_uncompressed += nested_stats["total_uncompressed_bytes"]

    return {
        "extracted_files": extracted_files,
        "total_uncompressed_bytes": total_uncompressed,
        "nested_archives_detected": sorted(nested_archives),
    }


def safe_extract_tar(archive_path: Path, dest_dir: Path) -> Dict[str, Any]:
    if not is_tar_signature(archive_path):
        raise ValueError(f"Invalid TAR archive: {archive_path}")

    free_bytes = shutil.disk_usage(dest_dir.parent).free
    staging = dest_dir.parent / f".staging_{dest_dir.name}"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True, exist_ok=True)

    extracted_files = 0
    total_uncompressed = 0
    try:
        with tarfile.open(archive_path, "r:*") as tf:
            members = tf.getmembers()
            for m in members:
                if m.issym() or m.islnk() or m.ischr() or m.isblk() or m.isfifo() or m.isdev():
                    raise ValueError(f"Unsafe link/device member rejected in TAR: {m.name}")
                check_safe_relpath(m.name)
                total_uncompressed += max(0, m.size)

            if total_uncompressed > free_bytes * 0.85:
                raise RuntimeError(f"Insufficient disk space for TAR extraction: {total_uncompressed} bytes")

            for m in members:
                rel = check_safe_relpath(m.name)
                target = (staging / rel).resolve()
                if not str(target).startswith(str(staging.resolve())):
                    raise ValueError(f"TAR path escaped staging: {m.name}")
                if m.isdir():
                    target.mkdir(parents=True, exist_ok=True)
                elif m.isfile():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    src = tf.extractfile(m)
                    if src is not None:
                        with src, open(target, "wb") as out:
                            shutil.copyfileobj(src, out, length=1024 * 1024)
                        extracted_files += 1

        if dest_dir.exists() and any(dest_dir.iterdir()):
            raise FileExistsError(f"Destination already populated: {dest_dir}")
        if dest_dir.exists():
            dest_dir.rmdir()
        os.replace(staging, dest_dir)
    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        raise

    return {"extracted_files": extracted_files, "total_uncompressed_bytes": total_uncompressed}


def acquire_source(
    source_cfg: Dict[str, Any],
    override_archive: Optional[Path] = None,
    override_dir: Optional[Path] = None,
    allow_download: bool = True,
) -> Dict[str, Any]:
    source_id = source_cfg["source_id"]
    extracted_dir = override_dir or Path(source_cfg["local_extracted_path"])
    archive_path = override_archive or Path(source_cfg["local_archive_path"])

    record: Dict[str, Any] = {
        "source_id": source_id,
        "name": source_cfg["name"],
        "url": source_cfg["url"],
        "doi": source_cfg["doi"],
        "license_documented": source_cfg["license_short"],
        "upstream_metadata": fetch_mendeley_license_info(source_cfg["api_metadata_url"])
        if source_cfg.get("api_metadata_url")
        else {},
        "provider_sha256": source_cfg.get("expected_sha256"),
        "local_archive_sha256": None,
        "archive_path": None,
        "archive_size_bytes": None,
        "extracted_path": str(extracted_dir),
        "status": "PENDING",
        "notes": [],
    }

    # Check if extracted directory already exists and is non-empty
    already_extracted = extracted_dir.exists() and any(extracted_dir.iterdir())
    if archive_path.exists():
        record["archive_path"] = str(archive_path)
        record["archive_size_bytes"] = archive_path.stat().st_size
        local_sha = compute_sha256_file(archive_path)
        record["local_archive_sha256"] = local_sha

        provider_sha = record.get("provider_sha256")
        if provider_sha and local_sha != provider_sha:
            raise ValueError(
                f"[{source_id}] SHA-256 mismatch! Expected {provider_sha}, got {local_sha}"
            )
        if not provider_sha:
            record["notes"].append(
                "No provider-supplied SHA-256 available from API; recorded local_archive_sha256 only (not proof of upstream integrity)."
            )

        if not already_extracted:
            print(f"📦 [{source_id}] Safely extracting {archive_path.name} -> {extracted_dir}")
            if is_zip_signature(archive_path):
                ext_stats = safe_extract_zip(archive_path, extracted_dir)
            elif is_tar_signature(archive_path):
                ext_stats = safe_extract_tar(archive_path, extracted_dir)
            else:
                raise ValueError(f"Unsupported archive format: {archive_path}")
            record["extraction_stats"] = ext_stats
            record["status"] = "EXTRACTED_FROM_ARCHIVE"
        else:
            record["status"] = "REUSED_EXISTING_EXTRACTED"
            record["notes"].append("Reused already-extracted directory; archive verified.")

    elif already_extracted:
        record["status"] = "EXISTING_EXTRACTED_NO_ARCHIVE"
        record["notes"].append("Archive missing; inventoried already-extracted directory. Archive checksum unavailable.")

    else:
        if not allow_download:
            record["status"] = "MISSING_ARCHIVE"
            record["notes"].append(f"Manual download required from {source_cfg['url']} to {archive_path}")
            return record

        api_files_url = source_cfg.get("api_files_url")
        file_info = fetch_mendeley_file_info(api_files_url) if api_files_url else None
        if not file_info or not (file_info.get("content_details") or {}).get("download_url"):
            record["status"] = "MANUAL_DOWNLOAD_REQUIRED"
            record["notes"].append(
                f"Documented public download endpoint returned no file link. Download manually from {source_cfg['url']} to {archive_path}"
            )
            return record

        dl_url = file_info["content_details"]["download_url"]
        dl_size = file_info.get("size")
        provider_sha = file_info["content_details"].get("sha256_hash")
        if provider_sha:
            record["provider_sha256"] = provider_sha

        print(f"⬇️ [{source_id}] Downloading {file_info.get('filename')} ({(dl_size or 0)/(1024**3):.2f} GB)...")
        download_file_stream(dl_url, archive_path, expected_size=dl_size)
        record["archive_path"] = str(archive_path)
        record["archive_size_bytes"] = archive_path.stat().st_size
        local_sha = compute_sha256_file(archive_path)
        record["local_archive_sha256"] = local_sha

        if provider_sha and local_sha != provider_sha:
            raise ValueError(f"[{source_id}] Downloaded file SHA-256 mismatch: {local_sha} != {provider_sha}")

        print(f"📦 [{source_id}] Safely extracting {archive_path.name} -> {extracted_dir}")
        ext_stats = safe_extract_zip(archive_path, extracted_dir)
        record["extraction_stats"] = ext_stats
        record["status"] = "DOWNLOADED_AND_EXTRACTED"

    # Deterministic file count summary of extracted directory
    all_extracted = list_files_deterministic(extracted_dir)
    record["extracted_file_count"] = len(all_extracted)
    return record


def main() -> int:
    parser = argparse.ArgumentParser(description="Phase A: Acquire and safely extract dataset sources.")
    parser.add_argument("--config", type=Path, default=PIPELINE_DIR / "config" / "pipeline.json", help="Path to pipeline.json")
    parser.add_argument("--multi15-archive", type=Path, default=None, help="Override path to multi15_v1 archive")
    parser.add_argument("--multi15-dir", type=Path, default=None, help="Override path to already-extracted multi15_v1 dir")
    parser.add_argument("--citrus-archive", type=Path, default=None, help="Override path to citrus_pk_v1 archive")
    parser.add_argument("--citrus-dir", type=Path, default=None, help="Override path to already-extracted citrus_pk_v1 dir")
    parser.add_argument("--no-download", action="store_true", help="Do not download missing archives automatically")
    args = parser.parse_args()

    cfg = load_config(args.config)
    inventory: Dict[str, Any] = {"sources": {}}

    multi_rec = acquire_source(
        cfg["sources"]["multi15_v1"],
        override_archive=args.multi15_archive,
        override_dir=args.multi15_dir,
        allow_download=not args.no_download,
    )
    inventory["sources"]["multi15_v1"] = multi_rec

    citrus_rec = acquire_source(
        cfg["sources"]["citrus_pk_v1"],
        override_archive=args.citrus_archive,
        override_dir=args.citrus_dir,
        allow_download=not args.no_download,
    )
    inventory["sources"]["citrus_pk_v1"] = citrus_rec

    inv_path = PIPELINE_DIR / "reports" / "source_inventory.json"
    atomic_write_json(inv_path, inventory)
    print(f"✅ Wrote source inventory: {inv_path}")

    for sid, rec in inventory["sources"].items():
        print(f"   • {sid}: {rec['status']} (files={rec.get('extracted_file_count', 0)})")
        if rec["status"] in ("MISSING_ARCHIVE", "MANUAL_DOWNLOAD_REQUIRED"):
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
