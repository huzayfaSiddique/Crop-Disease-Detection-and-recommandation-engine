# CropTriage: Spec-Driven Development (SDD) System Specification

> **Document Status**: Complete Architecture & Contract Specification  
> **Development Methodology**: Spec-Driven Development (SDD)  
> **Target System**: CropTriage (Crop Disease Identification & Decision Support)

---

## 1. System Data Flow & Interaction Sequence

This diagram specifies the exact sequence of actions and data payloads exchanged across every boundary in the system.

```mermaid
sequenceDiagram
    autonumber
    actor User as Farmer / User
    participant UI as React Frontend
    participant API as FastAPI Backend
    participant ML as PyTorch Engine (MobileNetV3)
    participant KB as Knowledge Base (diseases.json)

    User->>UI: 1. Selects/Drags Leaf Image
    Note over UI: Client validates file format (JPG/PNG) & size (<10MB)<br/>Generates instant local preview via URL.createObjectURL()
    User->>UI: 2. Clicks "Diagnose Crop"
    UI->>API: 3. POST /api/predict (multipart/form-data: file)
    
    Note over API: Reads image bytes into memory (PIL)<br/>Applies Resize(224,224) & Normalize()
    API->>ML: 4. Forward pass tensor [1, 3, 224, 224]
    ML-->>API: 5. Logits vector -> torch.softmax() -> [class_id, confidence]
    
    alt Confidence >= 0.60 (Diagnosable)
        API->>KB: 6. Lookup disease_id in knowledge base
        KB-->>API: 7. Return symptoms, organic & chemical remedies
        API-->>UI: 8. HTTP 200 JSON (Diagnosis + Triage Level + Remedies)
        UI-->>User: 9. Display Triage Card, Confidence Gauge & Treatment Tabs
    else Confidence < 0.60 (Uncertain / Ambiguous / Non-Leaf)
        API-->>UI: 8b. HTTP 200 JSON (status: "UNCERTAIN", top_guesses, tips)
        UI-->>User: 9b. Display Uncertainty Alert & "How to Retake Photo" Guide
    end
```

---

## 2. HCI Triage Decision Logic & Confidence State Machine

This diagram shows how the system prevents false trust by routing the user into calibrated UI states based on model certainty.

```mermaid
flowchart TD
    Start([User Uploads Image]) --> CheckFormat{Is valid image format<br/>& size < 10MB?}
    
    CheckFormat -- No --> ErrFormat[UI Error Banner: 'Please upload JPG or PNG under 10MB']
    
    CheckFormat -- Yes --> Preprocess[FastAPI: Convert to PIL Image & Normalize Tensor]
    Preprocess --> ModelInfer[MobileNetV3: Forward Pass & Softmax Calculation]
    
    ModelInfer --> CheckConf{What is the highest<br/>confidence score?}
    
    CheckConf -- "Score >= 85%" --> HighTrust[Triage Level: HIGH<br/>Color: Emerald Green<br/>Action: Direct diagnosis + Treatment plan]
    CheckConf -- "60% <= Score < 85%" --> ModTrust[Triage Level: MODERATE<br/>Color: Amber Yellow<br/>Action: Probable diagnosis + Side-by-side symptom verification]
    CheckConf -- "Score < 60%" --> LowTrust[Triage Level: UNCERTAIN<br/>Color: Rose Red<br/>Action: Refuse blind guess + Guide to retake photo]
    
    HighTrust --> RenderUI[Render React Diagnostic View]
    ModTrust --> RenderUI
    LowTrust --> RenderUI
```

---

## 3. Clear Visual Distinction: Classification vs. Object Detection

To eliminate confusion between the two tasks, this diagram contrasts their input, internal processing, dataset needs, and output.

```mermaid
flowchart TD
    subgraph CLASSIFICATION["IMAGE CLASSIFICATION (What CropTriage Uses)"]
        direction TB
        C_IN["Input: Entire Image of a Leaf"] --> C_MODEL["Model (MobileNetV3)<br/>Evaluates whole-image features"]
        C_MODEL --> C_OUT["Output: Single Label + Confidence<br/>Example: 'Tomato Early Blight' (94.2%)"]
        C_DATA["Dataset Needed: Folder names only<br/>Example: /dataset/Tomato_Early_blight/img1.jpg<br/>Manual Annotation: ZERO"]
    end

    subgraph DETECTION["OBJECT DETECTION (e.g., YOLO - NOT Recommended)"]
        direction TB
        D_IN["Input: Image containing leaf & background"] --> D_MODEL["Detector (YOLO)<br/>Scans image for localized bounding boxes"]
        D_MODEL --> D_OUT["Output: Coordinates [x, y, w, h] + label per box<br/>Example: 12 boxes around 12 individual spots"]
        D_DATA["Dataset Needed: Bounding box coordinates<br/>for every single lesion on every leaf.<br/>Manual Annotation: Hundreds of manual hours"]
    end
```

---

## 4. API Specification Contract (Spec-Driven Interface)

### Endpoint: `POST /api/predict`
Accepts an image and returns a calibrated diagnostic payload.

#### Request Specification:
- **Method**: `POST`
- **Content-Type**: `multipart/form-data`
- **Body Parameter**: `file` (Binary image: JPG, JPEG, PNG, max 10MB)

#### Response Specification (TypeScript / Pydantic Contract):

```typescript
export type TriageLevel = "HIGH" | "MODERATE" | "UNCERTAIN";

export interface TreatmentPlan {
  cultural_practices: string[];  // e.g. "Prune lower leaves to increase airflow"
  organic_controls: string[];    // e.g. "Apply copper fungicide or neem oil"
  chemical_controls: string[];   // e.g. "Apply chlorothalonil according to label"
}

export interface PredictionSuccessResponse {
  status: "SUCCESS";
  disease_id: string;            // e.g. "tomato_early_blight"
  disease_name: string;          // e.g. "Tomato Early Blight"
  crop: string;                  // e.g. "Tomato"
  confidence: number;            // e.g. 0.942 (0.0 to 1.0)
  triage_level: TriageLevel;     // "HIGH" | "MODERATE" | "UNCERTAIN"
  explanation: string;           // Plain-language summary of confidence
  symptoms: string[];            // Hallmark symptoms to verify visually
  reference_image_url: string;   // Reference photo for side-by-side verification
  treatments: TreatmentPlan;
}

export interface PredictionUncertainResponse {
  status: "UNCERTAIN";
  top_prediction: string;
  confidence: number;            // < 0.60
  triage_level: "UNCERTAIN";
  message: string;               // "Image is ambiguous or symptoms are not clearly diagnostic."
  retake_guidance: string[];     // ["Lay leaf flat on plain background", "Ensure bright natural light", "Hold camera steady"]
}

export interface ErrorResponse {
  status: "ERROR";
  error_code: "INVALID_FILE_TYPE" | "FILE_TOO_LARGE" | "INFERENCE_FAILURE";
  detail: string;
}
```

---

## 5. Frontend Finite State Machine (UI Contract)

The React user interface strictly implements the following finite states:

```mermaid
stateDiagram-v2
    [*] --> Idle: Application Loaded
    
    Idle --> ImageSelected: User selects/drops file
    ImageSelected --> Idle: User clicks 'Remove Image'
    
    ImageSelected --> Analyzing: User clicks 'Diagnose Crop'
    
    Analyzing --> HighConfidenceView: API returns confidence >= 0.85
    Analyzing --> ModerateConfidenceView: API returns 0.60 <= confidence < 0.85
    Analyzing --> UncertainView: API returns confidence < 0.60
    Analyzing --> ErrorView: Network or 4xx/5xx API error
    
    HighConfidenceView --> ImageSelected: User uploads new image
    ModerateConfidenceView --> ImageSelected: User uploads new image
    UncertainView --> ImageSelected: User clicks 'Retake Photo'
    ErrorView --> Idle: User clicks 'Try Again'
```

---

## 6. Gherkin Acceptance Criteria (HCI Verification Specs)

### Scenario 1: High-Confidence Diagnosis Flow
```gherkin
Given a user is on the CropTriage homepage
When the user uploads a clear image of a tomato leaf infected with Early Blight
And the user clicks "Diagnose Crop"
Then the system returns a confidence score >= 0.85
And the UI displays an Emerald Green "High Confidence" badge
And the UI shows the side-by-side reference image of Early Blight
And the user can view tabbed treatment options (Cultural, Organic, Chemical)
```

### Scenario 2: Low-Confidence / Ambiguous Image Graceful Rejection
```gherkin
Given a user uploads a blurry photo or an ambiguous leaf
When the model evaluates the image and top confidence is < 0.60
Then the system must NOT declare a definitive disease
And the UI displays a Rose Red "Uncertain Diagnosis" alert
And the UI provides 3 bullet points on how to capture a better leaf photograph
And the user is given a 1-tap button to replace the image
```

### Scenario 3: Non-Image Upload Prevention
```gherkin
Given a user attempts to upload a PDF or text file
When the file is selected
Then client-side validation rejects the file immediately before sending to API
And an alert informs the user: "Only JPG, JPEG, and PNG images are supported."
```
