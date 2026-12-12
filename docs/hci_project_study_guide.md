# Complete Study Guide: Crop Disease HCI Project (CropTriage)

This guide is designed to be **efficient and practical**. You do **not** need to master all of computer science or deep learning theory to pull off this project; you only need the specific, high-yield tools that connect this system.

---

## Roadmap Overview

```mermaid
flowchart LR
    M1["1. PyTorch & Transfer Learning"] --> M2["2. FastAPI Backend API"]
    M3["3. Figma & HCAI Design"] --> M4["4. React + Tailwind Frontend"]
    M2 --> M5["5. Integration & Usability Testing (SUS)"]
    M4 --> M5
```

---

## Module 1: Machine Learning & Transfer Learning (PyTorch)
*Goal: Fine-tune MobileNetV3 on a subset of PlantVillage and export the model file (`model.pth`).*

### What to Learn (High-Yield):
1. **PyTorch Datasets & Loaders:**
   - How `torchvision.datasets.ImageFolder` automatically maps folders to class labels.
   - Using `torch.utils.data.DataLoader` for batching (`batch_size=32`, `shuffle=True`).
2. **Image Preprocessing & Transforms (`torchvision.transforms`):**
   - Resizing to $224 \times 224$ pixels.
   - Converting images to Tensors (`transforms.ToTensor()`).
   - Normalizing using standard ImageNet values:
     `transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])`.
   - Simple data augmentation: `RandomHorizontalFlip()`, `RandomRotation(15)`.
3. **Transfer Learning Workflow:**
   - Loading pretrained weights: `torchvision.models.mobilenet_v3_small(weights='DEFAULT')`.
   - Freezing backbone features: `for param in model.parameters(): param.requires_grad = False`.
   - Replacing the classification head: `model.classifier[3] = nn.Linear(in_features, num_classes)`.
4. **Model Evaluation & Metrics:**
   - Computing Top-1 Accuracy, Precision, Recall, and Macro F1-score using `scikit-learn` (`classification_report`).
   - Generating a **Confusion Matrix** with `seaborn.heatmap()` to show your professor which diseases get confused with each other.

### 🚫 What to Skip:
- Don't study building neural networks from scratch.
- Don't study RNNs, LSTMs, Transformers, or generative models.
- Don't spend days tuning complex hyperparameter grids. 10–15 epochs on Google Colab GPU is plenty.

---

## Module 2: Backend Development (FastAPI + Inference)
*Goal: Build an API that accepts an uploaded image file and returns a JSON diagnosis in < 200ms.*

### What to Learn:
1. **FastAPI Fundamentals:**
   - Creating the app instance and defining basic routes (`@app.get('/')`, `@app.post('/api/predict')`).
   - Handling file uploads with `UploadFile = File(...)`.
2. **In-Memory PyTorch Inference:**
   - Reading uploaded bytes into PIL without saving to disk:
     ```python
     from PIL import Image
     import io
     image = Image.open(io.BytesIO(await file.read())).convert('RGB')
     ```
   - Applying the evaluation transforms and running inference inside `torch.no_grad()`:
     ```python
     with torch.no_grad():
         output = model(tensor_img)
         probabilities = torch.softmax(output, dim=1)[0]
     ```
3. **CORS Middleware:**
   - Enabling `CORSMiddleware` so your React frontend (on port 5173/3000) can communicate with FastAPI (on port 8000).
4. **Structured JSON Responses:**
   - Pairing the predicted class ID with a local JSON knowledge base containing:
     - Confidence score (float)
     - Human-readable disease name
     - Symptoms
     - Organic treatment & chemical advice

### 🚫 What to Skip:
- Databases (PostgreSQL/SQLAlchemy) — you can store treatment recommendations in a simple `diseases.json` file.
- User authentication, passwords, or JWT tokens — unnecessary for the initial scope.

---

## Module 3: Human-Centered AI (HCAI) & UI/UX Design (Figma)
*Goal: Design the wireframes and visual components focusing on trust, explainability, and error handling.*

### What to Learn:
1. **Figma Core Skills:**
   - Frames, Auto-layout (for responsive cards and buttons), and basic components.
2. **Human-Centered AI Design Principles (Google PAIR / Microsoft HAX):**
   - **Confidence Calibration:** Never show just `0.942`. Design a visual gauge:
     - 🟢 **High Confidence (>85%)**: Clear diagnosis + treatment.
     - 🟡 **Moderate Confidence (60–85%)**: Diagnosis + suggestion to verify symptoms.
     - 🔴 **Uncertain (<60%)**: Explicit alert refusing to guess blindly, asking to retake the photo.
   - **Visual Verification UX:** Side-by-side comparison showing the user's photo next to an archetypal reference photo of that disease.
   - **Graceful Error States:** Designing helpful screens for non-leaf uploads or blurry images.
   - **Progressive Disclosure:** First screen shows only the vital verdict; expandable tabs show deep agronomic advice.

---

## Module 4: Frontend Development (React + Tailwind CSS)
*Goal: Build an accessible, clean, responsive web interface.*

### What to Learn:
1. **React State & Hooks:**
   - `useState` for:
     - Selected file / image preview URL
     - Loading state (`isLoading`)
     - Prediction response (`result`)
     - Error messages (`errorMessage`)
2. **Client-Side Image Handling:**
   - Instantly showing an image preview before sending it to the backend using `URL.createObjectURL(file)`.
   - File validation (rejecting files > 10MB or non-image types).
3. **API Integration (`fetch` or `axios`):**
   - Sending `multipart/form-data`:
     ```javascript
     const formData = new FormData();
     formData.append('file', selectedFile);
     const res = await fetch('http://localhost:8000/api/predict', {
       method: 'POST',
       body: formData,
     });
     ```
4. **Tailwind CSS Basics:**
   - Clean card layouts (`rounded-2xl shadow-md p-6 bg-white`).
   - Status badges with conditional colors (`bg-emerald-100 text-emerald-800` vs `bg-amber-100`).
   - Accessible tab controls for switching between "Symptoms", "Organic Remedies", and "Chemical Spray".

---

## Module 5: HCI Usability Testing & Academic Evaluation
*Goal: Formally test the tool with 5–10 real people and generate credible academic usability data.*

### What to Learn:
1. **Concurrent Think-Aloud (CTA) Protocol:**
   - How to instruct a participant to speak their thoughts out loud as they navigate without you interrupting or guiding them.
2. **Task-Based Scenario Design:**
   - *Scenario 1:* "You suspect your tomato plant has early blight. Upload this photo and find out if it's safe to use an organic spray."
   - *Scenario 2:* "Upload this intentionally blurry photo and tell me what the app instructs you to do."
3. **System Usability Scale (SUS):**
   - The standardized 10-item Likert scale questionnaire (e.g., *"I found the system unnecessarily complex"*, *"I felt very confident using the system"*).
   - The standard SUS scoring formula (converts 10 questions into a 0–100 benchmark score).
   - Target benchmark: **> 75** (Grade A / "Good to Excellent").
4. **Synthesizing Feedback into UI Improvements:**
   - Documenting "Before vs. After" changes (e.g., *"Users couldn't understand confidence decimals, so we redesigned it into a color-coded gauge in iteration 2"*).

---

## Recommended Free Resources & Documentation

| Topic | Best Direct Resource | What to Read/Watch |
| :--- | :--- | :--- |
| **PyTorch Transfer Learning** | Official PyTorch Tutorial | *"Transfer Learning for Computer Vision Tutorial"* on pytorch.org |
| **FastAPI File Uploads** | Official FastAPI Docs | Section: *Request Files & Form Data* |
| **React Fundamentals** | react.dev | *"Quick Start"* and *"Describing the UI"* |
| **HCAI Guidelines** | Google People + AI Guidebook | Chapters on *Explainability* and *Errors & Failing Gracefully* |
| **Usability Testing (SUS)** | Usability.gov / Nielsen Norman Group | Articles on *System Usability Scale (SUS)* and *Think Aloud Protocol* |
