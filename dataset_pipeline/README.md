# Five-Crop Leaf Disease Dataset & Kaggle Training Pipeline

Self-contained, reproducible pipeline implementing `CROP_DISEASE_PIPELINE_IMPLEMENTATION.md` for five crop categories (`Tomato`, `Potato`, `Wheat`, `Citrus`, `Chilli`) using leaf-only photography.

## Directory Layout

- `config/pipeline.json` — Fixed sources, seeds (`42`), split ratios (`70/15/15`), deduplication thresholds, and packaging options.
- `config/label_mapping.csv` — Explicit per-folder mapping (`include`, `exclude`, `review`) built from Phase B source inspection.
- `scripts/acquire.py` — Phase A: Acquire/verify archives by signature & SHA-256 and safely extract (including nested archives) without path traversal or archive bombs.
- `scripts/inspect_sources.py` — Phase B: Recursive source tree, raw class counts, unknown-label report, and deterministic contact sheets.
- `scripts/build_dataset.py` — Phase D & E: Strict Pillow decode, EXIF stripping, global pixel SHA-256 & 64-bit pHash deduplication, conflict quarantine, Union-Find sibling grouping, and 70/15/15 stratified group splits.
- `scripts/validate_dataset.py` — Phase F: Hard validation gates for schema, checksums, cross-split leakage, and crop coverage.
- `scripts/package_kaggle.py` — Phase G & H: Atomic `images.zip` packaging with CRC verification, `ATTRIBUTION.md`, `dataset_card.md`, `checksums.sha256`, and gated private Kaggle upload.
- `tests/test_pipeline.py` — Synthetic end-to-end test suite verifying cleaning, deduplication, conflict quarantine, leakage prevention, and packaging.
- `notebooks/train_five_crops.ipynb` — Phase I: Kaggle GPU training notebook (`MobileNetV3-Large`, PyTorch, aspect-preserving `PadToSquare`, class-weighted loss, Macro-F1 checkpointing, per-crop & per-source evaluation).

## Setup & Run Order

```bash
cd dataset_pipeline
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

python scripts/acquire.py --config config/pipeline.json
python scripts/inspect_sources.py --config config/pipeline.json
# Review reports/raw_class_counts.csv, reports/unknown_labels.csv, and reports/contact_sheets/
# Populate config/label_mapping.csv from observed paths
python scripts/build_dataset.py --config config/pipeline.json --mapping config/label_mapping.csv
python -m pytest -q
python scripts/validate_dataset.py --config config/pipeline.json
python scripts/package_kaggle.py --config config/pipeline.json
```

## Local Inference on the Trained Five-Crop Model
Run the extracted TorchScript bundle (`models/v1_five_crops/model_scripted.pt`) using the workspace Python environment containing PyTorch:
```bash
python dataset_pipeline/scripts/predict_five_crops.py <path_to_leaf_image>
```

## Kaggle Upload Notes (Private by Default)
1. Confirm upstream third-party redistribution terms inside `multi15_v1` (which aggregates multiple datasets under a CC BY 4.0 Mendeley wrapper) before any public release; keep Kaggle visibility **Private**.
2. Set `kaggle_username` in `config/pipeline.json` and configure `~/.kaggle/kaggle.json` or `~/.kaggle/access_token` (`chmod 600`), or upload files from `data/kaggle_upload/` manually via `https://www.kaggle.com/datasets`.
3. Only run `python scripts/package_kaggle.py --config config/pipeline.json --upload` after rights review and explicit approval.
