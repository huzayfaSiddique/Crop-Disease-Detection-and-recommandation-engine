# Implementation Plan: Crop Disease Identification & HCI Application

## Goal Description
Build a human-centered web application that enables users (farmers, agricultural students, and hobbyists) to upload a plant leaf image, receive a reliable disease diagnosis, understand the confidence score, and get actionable treatment recommendations.

The system consists of two major pillars:
1. **The AI System**: A transfer learning model (MobileNetV3) trained on the PlantVillage dataset performing **Image Classification**.
2. **The HCI Application**: An intuitive, accessible frontend (React/TypeScript/Tailwind) communicating with a FastAPI backend that turns raw AI predictions into practical, trustworthy guidance.

---

## Key Conceptual Clarity: Classification vs. Object Detection

```mermaid
flowchart TD
    subgraph CLASSIFICATION["IMAGE CLASSIFICATION (Recommended for CropTriage)"]
        direction TB
        C1["Input: Whole leaf photo"] --> C2["Model looks at entire image texture"]
        C2 --> C3["Output: Single Label + Confidence<br/>e.g., 'Tomato Early Blight' (94.2%)"]
        C3 --> C4["Dataset: Images sorted in class folders<br/>Manual Coordinate Annotation: NONE"]
    end

    subgraph DETECTION["OBJECT DETECTION (YOLO - Not Recommended for This Scope)"]
        direction TB
        D1["Input: Leaf photo with background"] --> D2["Model scans for localized objects"]
        D2 --> D3["Output: Multiple Bounding Boxes [x, y, w, h]<br/>e.g., Box around spot #1, Box around spot #2"]
        D3 --> D4["Dataset: Requires hand-drawing boxes around thousands of lesions<br/>Manual Coordinate Annotation: EXTREME"]
    end
```

### Why Image Classification is the Right Choice
1. **Dataset Compatibility**: The standard PlantVillage dataset provides images categorized into folder classes. It does **not** provide bounding box coordinates for individual lesions.
2. **HCI Alignment**: In agricultural advisory systems, a farmer primarily needs to know **"What disease is affecting my crop and what should I do?"**, not coordinate boxes around every lesion.
3. **Complexity & Risk**: Object detection requires complex annotation tools (LabelImg, Roboflow), custom loss functions, and heavy architectures (YOLO), diverting time away from the core HCI evaluation.

---

## Transfer Learning Concept & Pipeline

Transfer learning leverages a model (like **MobileNetV3**) that has already been trained on millions of diverse images (ImageNet). The model already understands fundamental visual features: edges, textures, shapes, and color gradients.

```mermaid
flowchart LR
    A["1. Pretrained MobileNetV3<br/>(Trained on 1.4M ImageNet Photos)"] --> B["2. Freeze Backbone<br/>(Lock visual feature extractor)"]
    B --> C["3. Replace Final Layer<br/>(Set output size to our 10 disease classes)"]
    C --> D["4. Train Head on PlantVillage<br/>(Adam Optimizer, 5-10 Epochs)"]
    D --> E["5. Fine-Tune Top Layers<br/>(Low learning rate 1e-4)"]
    E --> F["6. Export Model<br/>(model.pth for FastAPI)"]
```

---

## Academic & Technical Justification for Transfer Learning
*(Use these points in your project report, defense, and presentation)*

1. **Industry Best Practice**:
   In production machine learning (Google, Apple, Microsoft, agri-tech startups), training vision models from scratch is considered an anti-pattern unless researching novel fundamental layer math. Transfer learning is the gold-standard engineering practice.
2. **Combating Overfitting on Limited Domain Data**:
   Plant disease datasets contain thousands—not millions—of images. Training deep networks from scratch on small datasets leads to severe overfitting (memorizing backgrounds instead of lesions). Pretrained weights act as powerful visual regularizers.
3. **Alignment with HCI Research Goals**:
   In an HCI project, the grading rubric focuses on **human interaction, cognitive friction, explainability, trust, and usability**. A poorly trained scratch model that hallucinates predictions invalidates usability testing because users cannot evaluate whether the advisory interface actually helps them.
4. **Computational Sustainability & Edge Feasibility**:
   MobileNetV3 was explicitly engineered by Google researchers for lightweight mobile/edge inference (low memory footprint, fast latency), making it the most realistic architecture for rural agricultural settings with limited connectivity.

---

## User Review Required

> [!IMPORTANT]
> **Scope of Crops**: PlantVillage contains 38 classes across 14 crops. For an HCI-focused project, training on a curated subset (e.g., **Tomato: 10 classes** or **Tomato + Potato + Pepper: 15 classes**) is strongly recommended. This guarantees high model accuracy, faster iteration, and deeper focus on UI/UX, symptom explanation, and user testing.

---

## Open Questions

> [!NOTE]
> 1. **Target Crop Selection**: Would you prefer to focus exclusively on **Tomatoes** (9 diseases + 1 healthy class), or a multi-crop subset (e.g., Tomato, Potato, Corn)?
> 2. **Target Audience**: Are we designing the UI primarily for rural field farmers (requiring high contrast, simple icons, large touch targets) or agricultural extension workers/students?
> 3. **Deployment Target**: Will this be run locally on your machine for demonstration, or do you plan to deploy it on a cloud service (e.g., Hugging Face Spaces / Render / Vercel)?

---

## Proposed Spec-Driven Project Architecture

```mermaid
flowchart TD
    subgraph CLIENT["Client Layer (React + Tailwind)"]
        UI["Image Upload & Preview UI"]
        StateEngine["Frontend State Engine (FSM)<br/>(Idle / Analyzing / HighTrust / Uncertain)"]
        DiagnosisView["Triage & Treatment Card View"]
    end

    subgraph BACKEND["Server Layer (FastAPI REST API)"]
        API["/api/predict Endpoint"]
        Validator["Image Validator (Format & Size)"]
        Preprocess["PIL Preprocessor<br/>(Resize 224x224, Normalize Tensor)"]
    end

    subgraph ENGINE["Intelligence Layer"]
        Model["MobileNetV3 PyTorch Model<br/>(Inference with torch.no_grad())"]
        KB[("Knowledge Base (diseases.json)<br/>Symptoms & Organic/Chemical Remedies")]
    end

    UI -->|"1. User selects image"| StateEngine
    StateEngine -->|"2. POST /api/predict (multipart file)"| API
    API -->|"3. Stream bytes"| Validator
    Validator -->|"4. Clean image"| Preprocess
    Preprocess -->|"5. Tensor [1, 3, 224, 224]"| Model
    Model -->|"6. Softmax class index + confidence"| API
    API -->|"7. Query disease ID"| KB
    KB -->|"8. Return treatment payload"| API
    API -->|"9. Return JSON Contract"| StateEngine
    StateEngine -->|"10. Render calibrated state"| DiagnosisView
```

### Phase 1: Requirements & Scope Definition
- Select supported crop(s) and specific disease classes.
- Define HCI design goals:
  - Explainability: Don't just display `0.94`; explain what high vs. low confidence means.
  - Error states: Handling blurred images, non-leaf uploads, or out-of-distribution plants.
  - Actionability: Pair every diagnosis with causes, symptoms, and organic/chemical treatments.

### Phase 2: Dataset Preparation
- Download PlantVillage dataset (via Kaggle or Torchvision datasets).
- Filter down to the agreed subset of classes.
- Stratified train/val/test split:
  - **70% Training**
  - **15% Validation** (for hyperparameter tuning & early stopping)
  - **15% Testing** (unseen evaluation)
- Preprocessing pipeline:
  - Resize to $224 \times 224$ pixels.
  - Data augmentation for training: RandomHorizontalFlip, RandomRotation(15), ColorJitter.
  - Normalization using standard ImageNet mean and std:
    `mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]`.

### Phase 3: Model Training via Transfer Learning
- **Model**: `torchvision.models.mobilenet_v3_small` or `mobilenet_v3_large`.
- **Step 1**: Freeze backbone features; train only the classifier layer with Adam optimizer ($lr = 10^{-3}$) for 5–10 epochs.
- **Step 2**: Unfreeze the last feature blocks; fine-tune end-to-end with a lower learning rate ($lr = 10^{-4}$ or $10^{-5}$) for 5–10 epochs.
- **Evaluation Metrics**:
  - Top-1 Accuracy
  - Precision, Recall, and Macro F1-Score
  - Confusion Matrix plot (identifies which diseases get confused with each other).
- **Artifacts Generated**: `crop_model.pth` and `class_indices.json`.

### Phase 4: UI/UX Design (HCI Focus in Figma)
Design 4 primary screens with clear user flows:
1. **Home / Hero Screen**: Clear call-to-action ("Identify Plant Disease"), sample instructions on how to photograph leaves.
2. **Upload & Preview Screen**: Drag-and-drop zone, camera capture option, image preview, image removal/replacement.
3. **Diagnosis & Confidence Screen**:
   - Visual gauge for confidence (e.g., High >85%, Moderate 60-85%, Low <60%).
   - Clear warning if the model is uncertain, suggesting retaking the photo with better lighting.
4. **Treatment & Advisory Screen**:
   - Tabbed layout: "Symptoms", "Causes", "Organic Control", "Chemical Control".
   - Print/Save summary option.

### Phase 5: Frontend Development (React + TypeScript + Tailwind)
- Component hierarchy:
  - `Navbar.tsx` & `Footer.tsx`
  - `ImageUploader.tsx`: Drag-and-drop, file type & size validation (< 10MB, JPG/PNG).
  - `PredictionCard.tsx`: Disease title, crop tag, confidence meter.
  - `TreatmentInfo.tsx`: Practical agronomic recommendations.
  - `ErrorBanner.tsx`: User-friendly handling of server downtime or non-leaf photos.
- Implement mock mode first (simulating API delay and mock responses) to test UI interactions immediately.

### Phase 6: Backend API (FastAPI)
- Endpoints:
  - `GET /health`: API status and loaded model info.
  - `POST /api/predict`: Accepts `multipart/form-data` image file.
  - `GET /api/diseases/{disease_id}`: Detailed encyclopedia data for any disease.
- Processing pipeline:
  1. Validate image format (reject non-image files).
  2. Load image into PIL, apply inference transforms.
  3. Run forward pass through PyTorch model in `torch.no_grad()` mode.
  4. Compute `softmax` probabilities.
  5. Fetch disease information from local JSON knowledge base.
  6. Return structured JSON response.

### Phase 7: System Integration & End-to-End Verification
- Connect React frontend to FastAPI backend.
- Handle edge cases:
  - Network timeouts.
  - Ambiguous predictions (top 2 classes have similar probability).
  - Non-leaf image detection (low confidence across all classes).

### Phase 8: Usability Testing (HCI Evaluation)
Conduct structured usability evaluation with 5–8 participants:
- **Core Tasks**:
  1. Navigate to diagnosis tool from landing page.
  2. Upload an image of an infected leaf.
  3. Determine the predicted disease and how confident the system is.
  4. Find the recommended organic treatment.
  5. Upload a second image.
- **Data Collection**:
  - Task completion rate & time on task.
  - Think-aloud comments and pain points.
  - **System Usability Scale (SUS)**: 10-question standardized questionnaire (Target score: > 75).

### Phase 9: Iteration & Final HCI Presentation
- Refine UI based on usability test findings (e.g., make low-confidence warnings clearer, simplify technical terminology).
- Compile HCI project documentation:
  - Persona & User Journey Map.
  - Wireframes vs. Final Interface comparison.
  - Usability testing results (SUS scores, quotes, before/after fixes).
  - AI model evaluation metrics (Confusion Matrix, F1-scores).

---

## Verification Plan

### Automated Verification
- **ML Pipeline**: Run evaluation script generating accuracy, precision, recall, F1, and saving `confusion_matrix.png`.
- **Backend API**: Pytest suite testing `/health`, `/api/predict` with valid/invalid image inputs.
- **Frontend**: Build verification (`npm run build`) ensuring zero TypeScript/linting errors.

### Manual Verification
- Test with real leaf images taken under varied lighting.
- Test with out-of-domain images (e.g., a photo of a car or a dog) to verify graceful degradation and low-confidence warnings.
- User journey walkthrough from landing page to recommendation printout.
