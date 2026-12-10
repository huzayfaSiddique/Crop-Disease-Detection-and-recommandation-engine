"""Shared utilities for the Five-Crop Leaf Disease dataset pipeline."""
import hashlib
import json
import os
import shutil
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional


PIPELINE_DIR = Path(__file__).resolve().parent.parent


def load_config(config_path: Path) -> Dict[str, Any]:
    with open(config_path, "r", encoding="utf-8") as f:
        return json.load(f)


def compute_sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def compute_sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def make_run_id() -> str:
    return time.strftime("run_%Y%m%d_%H%M%S", time.gmtime())


def atomic_write_json(path: Path, payload: Any, indent: int = 2) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=indent)
        f.write("\n")
    os.replace(tmp, path)


def check_safe_relpath(rel_path: str) -> Path:
    """Validate that a relative path has no traversal, null bytes, or root anchor."""
    if not rel_path or "\x00" in rel_path:
        raise ValueError(f"Unsafe empty or null-byte path: {rel_path!r}")
    norm = rel_path.replace("\\", "/")
    if norm.startswith("/"):
        raise ValueError(f"Absolute path rejected: {rel_path!r}")
    p = Path(norm)
    if p.is_absolute() or ".." in p.parts:
        raise ValueError(f"Path traversal rejected: {rel_path!r}")
    return p


def safe_promote_dir(staging_dir: Path, target_dir: Path) -> None:
    """Atomically promote staging_dir to target_dir without destroying source files."""
    if target_dir.exists():
        # Preserve previous dir until swap succeeds
        backup = target_dir.parent / f".{target_dir.name}.bak_{int(time.time())}"
        os.replace(target_dir, backup)
        try:
            os.replace(staging_dir, target_dir)
        except Exception:
            os.replace(backup, target_dir)
            raise
        shutil.rmtree(backup, ignore_errors=True)
    else:
        target_dir.parent.mkdir(parents=True, exist_ok=True)
        os.replace(staging_dir, target_dir)


def list_files_deterministic(root: Path, extensions: Optional[Iterable[str]] = None) -> List[Path]:
    ext_set = {e.lower() for e in extensions} if extensions is not None else None
    found: List[Path] = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames.sort()
        filenames.sort()
        for fname in filenames:
            p = Path(dirpath) / fname
            if ext_set is None or p.suffix.lower() in ext_set:
                found.append(p)
    return found
