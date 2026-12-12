# Spec-Driven Implementation Plan: FastAPI Backend Layer (CropTriage)

## 1. Goal Description
The objective of this phase is to build a high-performance, asynchronous **FastAPI backend** for **CropTriage**. 

The backend acts as the bridge connecting the user-facing web dashboard to our trained **MobileNetV3** deep learning engine. It receives leaf image uploads, validates them in-memory, executes sub-30ms TorchScript model inference, applies our 3-tier **HCI Confidence State Machine**, and returns structured, actionable agronomic advice.

---

## 2. System Architecture & Request Lifecycle

```mermaid
flowchart TD
    Client["Client (Browser / React UI)"] -->|POST /api/predict<br/>multipart/form-data| API["FastAPI Endpoint (/api/predict)"]
    
    subgraph BACKEND["FastAPI Application Server"]
        API --> Val["Image Validator<br/>(Check MIME, Size < 10MB, Verify PIL Bytes)"]
        Val --> Pre["Preprocessor<br/>(Resize 224x224, Normalize Tensor)"]
        Pre --> Infer["TorchScript Inference Engine<br/>(model_scripted.pt, torch.no_grad())"]
        Infer --> Softmax["Softmax Logits -> Probabilities & Top-3"]
        Softmax --> Triage["HCI Triage State Engine<br/>(High >= 85% | Mod 60-84% | Uncertain < 60%)"]
        Triage --> KB["Knowledge Base Service<br/>(disease_info.json)"]
        KB --> Pack["Format Pydantic Diagnostic Response"]
    end
    
    Pack -->|HTTP 200 JSON| Client
```

---

## 3. API Contract Specifications

### 3.1 Primary Endpoint: `POST /api/predict`
Accepts an image file and returns a calibrated diagnostic payload.

- **Request**:
  - `Content-Type`: `multipart/form-data`
  - `file`: Binary image file (Supported: JPEG, PNG, WEBP; Max: 10 MB)
- **Response Schema** (`PredictionResponse`):

```json
{
  "success": true,
  "filename": "leaf_sample.jpg",
  "latency_ms": 22.4,
  "triage_level": "HIGH",
  "status_color": "EMERALD_GREEN",
  "confidence": 0.9666,
  "confidence_pct": "96.7%",
  "predicted_class": "Tomato___Tomato_Yellow_Leaf_Curl_Virus",
  "display_name": "Yellow Leaf Curl Virus (TYLCV)",
  "top3_predictions": [
    {
      "class_name": "Tomato___Tomato_Yellow_Leaf_Curl_Virus",
      "display_name": "Yellow Leaf Curl Virus (TYLCV)",
      "confidence": 0.9666,
      "confidence_pct": "96.7%"
    },
    {
      "class_name": "Tomato___Target_Spot",
      "display_name": "Target Spot",
      "confidence": 0.0111,
      "confidence_pct": "1.1%"
    },
    {
      "class_name": "Tomato___Bacterial_spot",
      "display_name": "Bacterial Spot",
      "confidence": 0.0053,
      "confidence_pct": "0.5%"
    }
  ],
  "action_guidance": "Model certainty is high. Safe for direct agronomic intervention.",
  "details": {
    "crop": "Tomato",
    "pathogen": "Begomovirus (transmitted by Whiteflies)",
    "urgency": "High",
    "symptoms": [
      "Severe upward curling and cupping of leaflets",
      "Prominent yellowing along leaf margins",
      "Stunted bushy growth"
    ],
    "organic_remedies": [
      "Pull up and destroy infected plants immediately",
      "Install bright yellow sticky traps for whitefly vectors"
    ],
    "chemical_remedies": [
      "Target whiteflies with systemic insecticides (Imidacloprid, Acetamiprid)"
    ],
    "prevention": [
      "Plant TYLCV-resistant hybrids",
      "Cover nursery beds with 50-mesh insect netting"
    ]
  },
  "retake_guidelines": null
}
```

> [!IMPORTANT]
> **Safety Behavior for Uncertain Images (`confidence < 0.60`)**:
> When `confidence < 0.60` (or for non-leaf photos):
> - `triage_level` is set to `"UNCERTAIN"`.
> - `status_color` is set to `"ROSE_RED"`.
> - `details.chemical_remedies` is set to `[]` (blanked out to prevent dangerous pesticide misuse).
> - `retake_guidelines` is populated with clear instructions on how to take a better photo.

---

### 3.2 Auxiliary Endpoints
1. `GET /api/health`
   - Returns server uptime, memory usage, active inference device (`CPU`), loaded model checkpoint name, and total supported disease classes.
2. `GET /api/diseases`
   - Returns the complete disease encyclopedia from `disease_info.json` for frontend reference tabs.
3. `GET /api/diseases/{disease_id}`
   - Returns single disease symptoms, biology, and remedies.

---

## 4. Proposed Directory Layout

```text
HCI_project/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py              # FastAPI app instance, CORS middleware, lifespan events
│   │   ├── config.py            # Server settings, paths, confidence thresholds, CORS origins
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   ├── routes.py        # /predict, /health, /diseases endpoint implementations
│   │   │   └── schemas.py       # Pydantic models for request & response validation
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── model_service.py # Singleton TorchScript model loader & fast inference worker
│   │   │   └── triage_service.py # HCI 3-tier confidence engine & metadata enricher
│   │   └── utils/
│   │       ├── __init__.py
│   │       └── image_utils.py   # In-memory PIL validation, format checks, transforms
│   ├── tests/
│   │   ├── __init__.py
│   │   ├── test_health.py       # Smoke test for /api/health
│   │   └── test_predict.py      # Automated tests for High, Mod, and Uncertain image uploads
│   └── requirements.txt         # fastapi, uvicorn[standard], python-multipart, pydantic, httpx
└── docs/
    └── backend_implementation_plan.md
```

---

## 5. Implementation Phases & Step-by-Step Sequence

### Phase 1: Dependencies & Configuration
- Create `backend/requirements.txt` with `fastapi`, `uvicorn[standard]`, `python-multipart`, `pydantic`, `httpx`.
- Install dependencies into `.venv`.
- Create `backend/app/config.py` linking directly to existing `ml/weights/model_scripted.pt` and `ml/data/disease_info.json`.

### Phase 2: Schemas & Defensive Utility Layers
- Implement `backend/app/api/schemas.py` defining strict Pydantic response models.
- Implement `backend/app/utils/image_utils.py` with **Multi-Layer Defensive Security**:
  1. **Double Extension Defense**: Inspects all file parts (e.g., `shell.php.jpg`, `exploit.sh.png`). If any inner segment contains an executable or script extension (`php`, `phtml`, `sh`, `bash`, `py`, `pl`, `cgi`, `exe`, `bat`, `cmd`, `js`, `jsp`), it is immediately rejected with HTTP 400.
  2. **Magic Byte Signature Verification**: Checks initial raw bytes to verify real image headers:
     - JPEG: `FF D8 FF`
     - PNG: `89 50 4E 47 0D 0A 1A 0A`
     - WEBP: `52 49 46 46 .... 57 45 42 50`
  3. **Deep In-Memory Decoding (`img.verify()`)**: Forces Pillow to parse the full internal pixel data stream. Polyglot files or disguised scripts raise `UnidentifiedImageError` and are blocked.
  4. **Zero-Disk Execution Boundary**: Raw image bytes are processed strictly in RAM (`io.BytesIO`) into normalized PyTorch tensors. Files are never saved to disk or granted execution permissions.
  5. **Payload Size Limit**: Hard ceiling of $\le 10\text{ MB}$.

### Phase 3: Inference Service & HCI Triage Engine
- Implement `backend/app/services/model_service.py`:
  - Singleton pattern: loads `model_scripted.pt` once during application startup.
  - Thread-safe inference execution inside `torch.no_grad()`.
- Implement `backend/app/services/triage_service.py`:
  - Maps predicted class index to human-readable names.
  - Applies calibrated thresholds ($\ge 85\%$ High, $60\% - 84\%$ Mod, $< 60\%$ Uncertain).
  - Strips chemical remedies if in `UNCERTAIN` state to protect crops.

### Phase 4: API Routes & FastAPI Lifespan App
- Implement `backend/app/api/routes.py` with `/predict`, `/health`, `/diseases`.
- Implement `backend/app/main.py` configuring:
  - CORS Middleware (allowing `http://localhost:5173`, `http://localhost:3000`).
  - Lifespan context manager for warm model loading on startup.
  - Interactive Swagger UI documentation at `/docs`.

### Phase 5: Automated Verification & Smoke Testing
- Write test suite in `backend/tests/test_predict.py`.
- Test real uploads using `ml/data/sample_images/` against the running server.
- Verify that inference runs in $< 30\text{ ms}$ and Swagger UI works cleanly.

---

## 6. Verification Plan

### Automated Tests
1. **Health Check Test**:
   ```bash
   pytest backend/tests/test_health.py
   ```
   *Asserts status 200, model loaded, device = CPU.*
2. **High-Confidence Prediction Test**:
   ```bash
   pytest backend/tests/test_predict.py -k test_high_confidence
   ```
   *Uploads `yellow_leaf_curl.jpg` $\rightarrow$ Asserts `triage_level == "HIGH"`, remedies present.*
3. **Safety Refusal Test (Uncertain / Invalid Image)**:
   ```bash
   pytest backend/tests/test_predict.py -k test_uncertain_refusal
   ```
   *Uploads `non_leaf_sample.jpg` $\rightarrow$ Asserts `triage_level == "UNCERTAIN"`, chemical treatments suppressed.*

### Manual Interactive Verification
1. Start server:
   ```bash
   source .venv/bin/activate
   uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload
   ```
2. Open browser to **`http://localhost:8000/docs`** (Interactive Swagger UI).
3. Click `POST /api/predict` $\rightarrow$ **Try it out** $\rightarrow$ select a leaf image $\rightarrow$ **Execute**.
4. Verify response time ($< 35\text{ ms}$) and calibrated JSON payload.
