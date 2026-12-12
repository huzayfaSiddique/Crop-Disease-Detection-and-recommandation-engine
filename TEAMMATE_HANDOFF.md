# CropTriage — Backend & Frontend Teammate Handoff Guide

This file summarizes everything the **Backend + Frontend** developer needs to integrate the trained **5-Crop + Out-of-Scope (`v2`) PyTorch model** into the application.

- **ML / Model Training (Handled separately)**: Trained `MobileNetV3-Large` TorchScript model (`model_scripted.pt`), class labels (`class_names.json`), and preprocessing config (`preprocessing_config.json`).
- **Backend + Frontend (Your Scope)**: FastAPI REST API (`backend/`) + Web UI (React / TypeScript / Tailwind).

---

## 1. Existing Project Structure & Key Files

- **Backend scaffold (FastAPI)**: `backend/`
  - App & CORS entrypoint: [backend/app/main.py](backend/app/main.py)
  - API routes: [backend/app/api/routes.py](backend/app/api/routes.py)
  - Pydantic schemas (API JSON contract): [backend/app/api/schemas.py](backend/app/api/schemas.py)
  - Config & thresholds: [backend/app/config.py](backend/app/config.py)
  - Model loader: [backend/app/services/model_service.py](backend/app/services/model_service.py)
  - HCI confidence triage: [backend/app/services/triage_service.py](backend/app/services/triage_service.py)
  - Image validation & preprocessing: [backend/app/utils/image_utils.py](backend/app/utils/image_utils.py)
- **Reference preprocessing / local inference script for the 5-crop model**:
  - [dataset_pipeline/scripts/predict_five_crops.py](dataset_pipeline/scripts/predict_five_crops.py)
- **Detailed HCI & Backend reference docs**:
  - [docs/backend_implementation_plan.md](docs/backend_implementation_plan.md)
  - [docs/crop_disease_hci_plan.md](docs/crop_disease_hci_plan.md)

---

## 2. Backend Endpoints (`http://localhost:8000`)

All API routes are mounted under `/api` in [backend/app/main.py](backend/app/main.py).

| Method & Endpoint | Request | Response Model | Purpose |
| :--- | :--- | :--- | :--- |
| **`POST /api/predict`** | `multipart/form-data` with field `file` (`.jpg`, `.jpeg`, `.png`, `.webp`, max `10 MB`) | `PredictionResponse` | Validates image security, preprocesses image, runs TorchScript inference, applies HCI confidence triage, and returns top-3 predictions + symptoms/remedies/retake tips. |
| **`GET /api/health`** | None | `HealthResponse` | Returns `status`, `uptime_seconds`, `device`, `model_loaded`, `model_path`, `num_classes`, and `supported_classes`. |
| **`GET /api/diseases`** | None | `List[DiseaseListItem]` | Lists all supported disease profiles (`class_name`, `display_name`, `crop`, `pathogen`, `urgency`) for frontend reference tabs. |
| **`GET /api/diseases/{class_name}`** | Path param `class_name` | `DiseaseDetails` | Returns full biological profile (`symptoms`, `organic_remedies`, `chemical_remedies`, `prevention`) or `404` if unknown. |
| **`GET /`** | None | Redirect | Redirects directly to interactive Swagger docs at `/docs`. |

### `POST /api/predict` Response Contract (`PredictionResponse`)

```json
{
  "success": true,
  "filename": "leaf.jpg",
  "latency_ms": 21.4,
  "triage_level": "HIGH",
  "status_color": "EMERALD_GREEN",
  "confidence": 0.962,
  "confidence_pct": "96.2%",
  "predicted_class": "Potato___Early_Blight",
  "display_name": "Early Blight",
  "top3_predictions": [
    {
      "class_name": "Potato___Early_Blight",
      "display_name": "Early Blight",
      "confidence": 0.962,
      "confidence_pct": "96.2%"
    }
  ],
  "action_guidance": "Definitive diagnosis...",
  "details": {
    "display_name": "Early Blight",
    "crop": "Potato",
    "pathogen": "...",
    "urgency": "Medium",
    "symptoms": ["..."],
    "organic_remedies": ["..."],
    "chemical_remedies": ["..."],
    "prevention": ["..."]
  },
  "retake_guidelines": null
}
```

### Triage & Safety Rules

- `triage_level` values: `"HIGH"` (`EMERALD_GREEN`), `"MODERATE"` (`AMBER_YELLOW`), `"UNCERTAIN"` (`ROSE_RED`).
- **Safety refusal behavior**: When confidence is below threshold **or** the model predicts `Out_of_Scope___Non_Leaf_or_Unsupported`:
  - `triage_level` must be `"UNCERTAIN"` (`"ROSE_RED"`).
  - `details.chemical_remedies` must be `[]` (locked to avoid wrong pesticide use).
  - `retake_guidelines` must be populated with photo-retake tips.

---

## 3. Model Package & Backend Updates Needed Before Running `v2`

The trained `v2` model export is ready in `dataset_pipeline/models/v2_five_crops_plus_ood/` and provides:
- `model_scripted.pt` (TorchScript CPU/GPU compiled `MobileNetV3-Large`)
- `class_names.json` (**16 classes** listed below)
- `preprocessing_config.json` (`image_size: 224`, `pad_to_square: true`, `mean: [0.485, 0.456, 0.406]`, `std: [0.229, 0.224, 0.225]`, `rejection_threshold: 0.8`)

### Exact 16 Classes (`v2`)

1. `Chilli___Healthy`
2. `Chilli___White_Spot`
3. `Citrus___Black_Spot`
4. `Citrus___Canker`
5. `Citrus___Greening`
6. `Citrus___Healthy`
7. `Out_of_Scope___Non_Leaf_or_Unsupported` *(Rejection / non-leaf / unsupported crop class)*
8. `Potato___Early_Blight`
9. `Potato___Healthy`
10. `Potato___Late_Blight`
11. `Tomato___Healthy`
12. `Tomato___Leaf_Blight`
13. `Tomato___Septoria_Leaf_Spot`
14. `Wheat___Brown_Rust`
15. `Wheat___Healthy`
16. `Wheat___Yellow_Rust`

### Small Backend Wiring Checklist (Currently Points to Old 10-Class Tomato Files)

1. **[backend/app/config.py](backend/app/config.py)**: Point `MODEL_SCRIPTED_PATH` and `CLASSES_PATH` to `dataset_pipeline/models/v2_five_crops_plus_ood/`, and set `DISEASE_INFO_PATH` to a 16-class JSON file.
2. **[backend/app/utils/image_utils.py](backend/app/utils/image_utils.py)**: Match `predict_five_crops.py` preprocessing (`ImageOps.exif_transpose` + `PadToSquare(fill=(114, 114, 114))` before `Resize((224, 224))`, `ToTensor`, ImageNet `Normalize`).
3. **[backend/app/services/triage_service.py](backend/app/services/triage_service.py)**:
   - Trigger `"UNCERTAIN"` whenever `top1_class.startswith("Out_of_Scope___")` OR `top1_conf < rejection_threshold`.
   - Derive fallback `crop` from `top1_class.split("___", 1)[0]` instead of defaulting to `"Tomato"` (same in [routes.py](backend/app/api/routes.py#L79)).
4. **Disease knowledge base (`disease_info.json`)**: Expand [ml/data/disease_info.json](ml/data/disease_info.json) (currently Tomato-only) to cover all 16 `v2` classes above.

---

## 4. Required Frontend Features (React / TypeScript / Tailwind)

> Backend CORS in [backend/app/config.py](backend/app/config.py) already allows `http://localhost:5173` (Vite) and `http://localhost:3000`.

### Required Views & Components

1. **Navigation & Scope Header (`Navbar` / `Footer`)**
   - Clearly indicate the 5 supported crops (`Chilli`, `Citrus`, `Potato`, `Tomato`, `Wheat`) and link between **Diagnose** and **Disease Library**.
   - Show live backend connection status badge via `GET /api/health`.
2. **Leaf Upload & Preview (`ImageUploader`)**
   - Drag-and-drop + file picker / mobile camera capture.
   - Client-side check: `.jpg/.jpeg/.png/.webp` and size `< 10 MB`.
   - Photo guidance tips (single leaf, good daylight, clean background) + image preview before submitting to `POST /api/predict`.
3. **Loading & Error States**
   - Analyzing indicator during inference; friendly error banner for HTTP `400` / `413` / server offline errors.
4. **Calibrated Diagnosis & Triage View (`PredictionCard` + `TreatmentInfo`)**
   - Render UI theme cleanly from `status_color` / `triage_level`:
     - **`HIGH` (`EMERALD_GREEN`)**: Show crop, `display_name`, confidence bar/gauge, `action_guidance`, `top3_predictions`, and full tabs (`Symptoms`, `Organic Remedies`, `Chemical Remedies`, `Prevention`).
     - **`MODERATE` (`AMBER_YELLOW`)**: Highlight "Verify Symptoms Before Acting" warning alongside the `symptoms` checklist and remedies.
     - **`UNCERTAIN` (`ROSE_RED`)**: Display non-leaf / out-of-scope / low-confidence refusal banner, hide chemical treatments (`chemical_remedies` is empty), and display `retake_guidelines`.
5. **Disease Library / Encyclopedia Screen**
   - Populate list/filters by crop using `GET /api/diseases`.
   - Fetch full disease details on selection via `GET /api/diseases/{class_name}`.

---

## 5. Local Run Command (Backend)

```bash
cd HCI_project
python -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload
```

- Interactive API docs (Swagger UI): **`http://localhost:8000/docs`**
