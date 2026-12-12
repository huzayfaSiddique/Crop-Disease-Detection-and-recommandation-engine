# CropTriage — Full Project Timeline & Current Status

**Goal:** Build a human-centered AI plant leaf disease helper covering **5 crops (`Chilli`, `Citrus`, `Potato`, `Tomato`, `Wheat`)** that gives safe, confidence-calibrated advice and refuses non-leaf or unsupported photos instead of guessing blindly.

**Role Split:**
- **ML & Dataset Pipeline (Completed by You):** Data curation, deduplication, transfer learning, OOD safety calibration, TorchScript export.
- **Backend Integration & Frontend UI (Next — Teammate):** Wire `v2` model into FastAPI `backend/` and build the React + Tailwind web app (see [TEAMMATE_HANDOFF.md](TEAMMATE_HANDOFF.md)).

---

## Visual Project Journey

```mermaid
flowchart TD
    S1["1. Project Kickoff & Specs (Nov 24)<br/>Defined HCI Safety Rules & 3-Tier Triage"] --> S2["2. Tomato Pilot Model (Nov 24 - Dec 5)<br/>MobileNetV3-Small 91.56% -> Large 99.60% Test Acc"]
    S2 --> S3["3. FastAPI Security Backend (Nov 25)<br/>4 API Endpoints + File Spoof Defense + Pytest"]
    S3 --> S4["4. 5-Crop Dataset Pipeline v1 (Dec 9)<br/>49k+ Raw Images -> Cleaned 11,097 Images / 15 Classes"]
    S4 --> S5["5. Train & Test v1 Model (Dec 9)<br/>95.92% Test Acc / 96.02% Macro F1"]
    S5 --> S6["6. Edge-Case Stress Test Found Bug<br/>v1 Falsely Accepted Non-Leaf Logo at 93.41%"]
    S6 --> S7["7. Build v2 Dataset With OOD Class (Dec 11)<br/>Added 16th Out_of_Scope Class -> 12,137 Clean Images"]
    S7 --> S8["8. Train & Verify v2 Model (Dec 12)<br/>96.71% Overall Acc / 99.36% OOD Rejection"]
    S8 --> S9["9. Repo Cleanup & Handoff (TODAY)<br/>YOU ARE HERE: ML Complete, Ready for Teammate"]
    S9 --> S10["10. Final Integration (Teammate Next)<br/>Wire v2 into FastAPI + Build React UI + HCI Testing"]
```

---

## Where We Stand Right Now (At a Glance)

| Workstream | Owner | Status | Verified Result |
| :--- | :--- | :---: | :--- |
| **Problem Definition & HCI Safety Design** | Both | ✅ Done | 3-tier confidence (`HIGH` / `MODERATE` / `UNCERTAIN`), chemical lock on unsafe predictions |
| **5-Crop + OOD Clean Dataset (`v2`)** | You | ✅ Done | `12,137` deduplicated, leakage-checked images across `16` classes (`0` validation errors) |
| **Transfer Learning Model (`v2` TorchScript)** | You | ✅ Done | **`96.71%` Test Accuracy**, **`97.09%` Macro F1**, **`99.36%` OOD Rejection**, `14 MB` FP32 |
| **FastAPI Backend Scaffold (v1 Tomato wired)** | Scaffold Done | 🟡 Needs `v2` Wiring | 4 endpoints working (`8/8` tests pass); needs path + 16-class `disease_info.json` update |
| **React + Tailwind Frontend UI** | Teammate | ⏳ Next Step | Specs & exact JSON contract documented in `TEAMMATE_HANDOFF.md` |
| **Usability Testing (SUS Score > 75)** | Both | ⏳ Final Step | Run with 5–8 users after frontend connects to `v2` backend |

---

## Step-by-Step Story of What We Built

### Phase 1: Architecture & HCI Safety Design (Nov 24, 2026)
- **What we did:** Defined the system specs in [docs/crop_disease_hci_plan.md](docs/crop_disease_hci_plan.md) and [docs/crop_triage_system_spec.md](docs/crop_triage_system_spec.md).
- **Key decision:** Chose **Image Classification (`MobileNetV3`)** paired with an **HCI Confidence Triage Engine**:
  - `HIGH (>= 85%)`: Green diagnosis + organic & chemical advice.
  - `MODERATE (60%–84%)`: Yellow warning + symptom verification checklist.
  - `UNCERTAIN (< 60% or Out_of_Scope)`: Red refusal — **locks chemical pesticide suggestions** and gives photo-retake tips.

### Phase 2: Single-Crop Tomato Pilot & Security Backend (Nov 24 – Dec 5, 2026)
- **Model pilot:** Proved transfer learning worked on Kaggle Tesla T4 GPUs — upgraded from `MobileNetV3-Small` (`91.56%` val acc) to **`MobileNetV3-Large`**, achieving **`99.60%` test accuracy** across 10 Tomato classes.
- **FastAPI Backend (`backend/`):** Built 4 endpoints (`POST /api/predict`, `GET /api/health`, `GET /api/diseases`, `GET /api/diseases/{class_name}`) with strict security guards (blocks double-extension spoofing like `shell.php.jpg`, checks JPEG/PNG/WEBP magic bytes, verifies full image decoding in RAM without touching disk).

### Phase 3: Scaling to 5 Crops & Clean Data Engineering — `v1` (Dec 9, 2026)
- **Why single-crop wasn't enough:** Expanded to **5 real crops (`Chilli`, `Citrus`, `Potato`, `Tomato`, `Wheat`)** using two Mendeley datasets (`multi15_v1` + Pakistani citrus `citrus_pk_v1`, nearly 50,000 raw files).
- **Data cleaning pipeline (`dataset_pipeline/`):**
  - Audited folders visually via contact sheets and filtered strictly to valid leaf classes (excluding fruits and noisy labels).
  - Stripped EXIF/GPS metadata, normalized labels to `Crop___Disease_Name`, and ran **exact SHA-256 + 64-bit pHash near-duplicate clustering** to prevent train/test data leakage.
  - Result: **`11,097` clean images across `15` classes** (`7,760` train / `1,669` val / `1,668` test).
- **`v1` Training Result:** `MobileNetV3-Large` achieved **`95.92%` test accuracy** and **`96.02%` Macro F1**.

### Phase 4: Finding & Fixing the Closed-Set AI Problem — `v2` (Dec 9 – Dec 12, 2026)
- **The bug we caught in real testing:** Because a standard 15-class classifier must put 100% Softmax probability somewhere among its 15 known leaves, stress-testing `v1` on a non-leaf graphic (`non_leaf_sample.jpg`) produced **`93.41%` false confidence as `Tomato___Healthy`**.
- **How we fixed it (`v2`):**
  - Built an Out-of-Scope (`Out_of_Scope___Non_Leaf_or_Unsupported`) 16th negative class from `imagenette2-160` everyday objects, excluded crops (like Rice), citrus fruits, and synthetic graphics (`1,040` clean OOD images after deduplication).
  - Kept all `v1` data untouched and built validated `v2` (`12,137` images across `16` classes, `0` validation errors).
  - Updated [train_five_crops.ipynb](dataset_pipeline/notebooks/train_five_crops.ipynb) (capping the OOD class loss weight at `<= 1.0` so it wouldn't overpower rare real diseases) and retrained on Kaggle GPUs.

### Phase 5: `v2` Verification, Compression Check & Teammate Handoff (Dec 12, 2026)
- **Quantization check:** Evaluated whether `INT8` quantization was needed — intentionally skipped it because the exported `FP32` TorchScript model (`model_scripted.pt`) is already **`14 MB`** and runs in **`~80–99 ms` on CPU**, while avoiding any quantization drift around our `0.80` safety threshold.
- **Workspace cleanup:** Removed ~11.6 GB of raw archives/staging folders, wrote [TEAMMATE_HANDOFF.md](TEAMMATE_HANDOFF.md), and confirmed all unit tests pass (`8/8` backend tests, `3/3` dataset pipeline tests).

---

## Proof of Progress: `v1` vs `v2` Model Comparison

| Metric | `v1` (15 Leaf Classes) | `v2` (15 Leaf + Out-of-Scope Class) |
| :--- | :---: | :---: |
| **Dataset Size** | `11,097` images | **`12,137` images** |
| **Overall Held-Out Test Accuracy** | `95.92%` | **`96.71%`** |
| **Macro F1-Score** | `96.02%` | **`97.09%`** |
| **15-Class Leaf-Only Accuracy** | `95.92%` | **`96.46%`** |
| **OOD / Non-Leaf Rejection Rate** | Not evaluated (`93.41%` false accept on `non_leaf_sample.jpg`) | **`99.36%`** (`100.00%` reject on `non_leaf_sample.jpg`) |
| **In-Distribution False Rejection Rate** | — | **`4.32%`** |

### Per-Crop Accuracy in Final `v2` Model
- **Chilli:** `100.00%` crop / **`100.00%` disease** (`96` test images)
- **Wheat:** `99.74%` crop / **`99.74%` disease** (`388` test images)
- **Potato:** `100.00%` crop / **`99.38%` disease** (`481` test images)
- **Citrus:** `100.00%` crop / **`94.51%` disease** (`91` test images)
- **Tomato:** `100.00%` crop / **`91.83%` disease** (`612` test images)

---

## What Remains (Teammate Action Items)
1. **Update `backend/`** to load `dataset_pipeline/models/v2_five_crops_plus_ood/` (see exact 4-item checklist in [TEAMMATE_HANDOFF.md](TEAMMATE_HANDOFF.md)).
2. **Build the React + Tailwind UI** connected to `/api/predict`, `/api/health`, `/api/diseases`, and `/api/diseases/{class_name}`.
3. **Run end-to-end HCI user testing** (5–8 participants + SUS usability survey).
