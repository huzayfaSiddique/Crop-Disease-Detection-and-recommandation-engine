# Spec-Driven Implementation Plan: Option 3 — Transfer Learning & Model Training Pipeline (CropTriage)

## 1. Goal Description
The objective of this phase is to build, train, evaluate, and export a high-performance, lightweight **MobileNetV3** vision model for crop disease classification using **Transfer Learning** on the PlantVillage dataset.

This phase establishes the foundational AI intelligence engine for the **CropTriage** platform. The exported artifacts (`model.pth`, `classes.json`, `disease_info.json`, and TorchScript weights) will directly power the FastAPI backend's `POST /api/predict` endpoint and the confidence-calibrated HCI interface.

---

## 2. Technical Architecture & Training Pipeline

```mermaid
flowchart TD
    Step1["1. DATA PREPARATION<br/>• PlantVillage Tomato (10 classes)<br/>• Split: 70% Train | 15% Val | 15% Test<br/>• Data Augmentation: Flips, Rotations, Jitter"]
    
    Step2["2. STAGED TRANSFER LEARNING<br/>• Pretrained MobileNetV3-Small (ImageNet)<br/>• Phase 1: Frozen Backbone, Train Head (lr=1e-3)<br/>• Phase 2: Fine-Tune Top Residual Blocks (lr=1e-4)"]
    
    Step3["3. EVALUATION & VALIDATION<br/>• Metrics: Accuracy (>93%), Precision, Recall, F1<br/>• Confusion Matrix Plot (Seaborn)<br/>• Calibration Check: High / Moderate / Uncertain"]
    
    Step4["4. ARTIFACT EXPORT<br/>• model.pth (PyTorch State Dict)<br/>• model_scripted.pt (TorchScript for FastAPI)<br/>• classes.json & disease_info.json"]

    Step1 --> Step2
    Step2 --> Step3
    Step3 --> Step4
```

### Stage Breakdown Summary

| Stage | Input | Key Operations | Output |
| :--- | :--- | :--- | :--- |
| **1. Data Preparation** | Raw PlantVillage images | Stratified splitting (70/15/15), Resizing ($224 \times 224$), Normalization, Augmentation | PyTorch DataLoaders (Train, Val, Test) |
| **2. Transfer Learning** | Pretrained MobileNetV3 | **Phase 1**: Train new 10-class head.<br/>**Phase 2**: Unfreeze top layers for fine-tuning. | Trained model weights with optimized features |
| **3. Evaluation** | Trained model + Test set | Multi-class metrics, Error analysis, Confusion matrix generation | `metrics.json` + `confusion_matrix.png` |
| **4. Export** | Best model checkpoint | Scripting with TorchScript, metadata compilation | Production-ready `model_scripted.pt` & `classes.json` |

---

## 3. Dataset Specification: Curated Tomato Subset

For maximum HCI diagnostic precision and realistic training times, we target the **Tomato** subset (10 classes), which represents the most comprehensive pathogen distribution in PlantVillage:

| Class ID | Technical Class Name | Human-Readable Name | Pathogen Type |
| :--- | :--- | :--- | :--- |
| `0` | `Tomato___Bacterial_spot` | Bacterial Spot (*Xanthomonas*) | Bacteria |
| `1` | `Tomato___Early_blight` | Early Blight (*Alternaria solani*) | Fungi |
| `2` | `Tomato___Late_blight` | Late Blight (*Phytophthora infestans*) | Oomycete (Water Mold) |
| `3` | `Tomato___Leaf_Mold` | Leaf Mold (*Passalora fulva*) | Fungi |
| `4` | `Tomato___Septoria_leaf_spot` | Septoria Leaf Spot (*Septoria lycopersici*) | Fungi |
| `5` | `Tomato___Spider_mites` | Two-Spotted Spider Mite Damage | Pest / Arachnid |
| `6` | `Tomato___Target_Spot` | Target Spot (*Corynespora cassiicola*) | Fungi |
| `7` | `Tomato___Tomato_Yellow_Leaf_Curl_Virus` | Yellow Leaf Curl Virus (TYLCV) | Virus (Whitefly vector) |
| `8` | `Tomato___Tomato_mosaic_virus` | Mosaic Virus (ToMV) | Virus (Mechanical/seed) |
| `9` | `Tomato___healthy` | Healthy Tomato Leaf | None |

> [!TIP]
> This 10-class set covers viral, bacterial, fungal, pest, and healthy leaves, creating the perfect test bed for HCI confidence gauges and differential diagnosis.

---

## 4. Hyperparameter & Architecture Specification

### 4.1 Neural Architecture: MobileNetV3-Small
- **Backbone**: MobileNetV3-Small (Depthwise separable convolutions + Squeeze-and-Excitation attention).
- **Classification Head**:
  ```python
  nn.Sequential(
      nn.Linear(in_features=576, out_features=256),
      nn.Hardswish(),
      nn.Dropout(p=0.2),
      nn.Linear(in_features=256, out_features=10)
  )
  ```
- **Total Parameters**: ~1.8M (Ultra-lightweight; CPU inference latency < 25ms).

### 4.2 Training Strategy (Two-Phase Staged Transfer Learning)
1. **Phase 1: Feature Extractor Lock (Epochs 1–5)**
   - Backbone parameters: `requires_grad = False`
   - Head parameters: `requires_grad = True`
   - Optimizer: `AdamW(lr=1e-3, weight_decay=1e-4)`
   - Loss Function: `CrossEntropyLoss(label_smoothing=0.05)`
2. **Phase 2: Deep Fine-Tuning (Epochs 6–15)**
   - Unfreeze backbone layers 9–11 (the final inverted residual stages)
   - Optimizer: `AdamW(lr=1e-4, weight_decay=1e-4)`
   - Learning Rate Scheduler: `CosineAnnealingLR(T_max=10, eta_min=1e-6)`
   - Early Stopping: Patience of 3 epochs on Validation Loss.

### 4.3 Data Preprocessing & Augmentation Contracts
- **Input Resolution**: $224 \times 224 \times 3$
- **Normalization Vector**:
  - $\mu = [0.485, 0.456, 0.406]$
  - $\sigma = [0.229, 0.224, 0.225]$
- **Augmentation Pipeline (Training)**:
  - `RandomResizedCrop(224, scale=(0.8, 1.0))`
  - `RandomHorizontalFlip(p=0.5)`
  - `RandomVerticalFlip(p=0.2)`
  - `RandomRotation(degrees=15)`
  - `ColorJitter(brightness=0.1, contrast=0.1, saturation=0.1)`

---

## 5. Execution Strategy: Dual-Path Training

Because your local machine operates without an NVIDIA GPU, we establish a **dual-path execution framework**:

```mermaid
flowchart TD
    Choice{"Select Training Environment"}
    
    Choice -->|Recommended| PathA["Path A: Google Colab (Free T4 GPU)<br/>• 5–8 min training time<br/>• Zero local environment conflicts<br/>• Exports model.pth & classes.json directly"]
    
    Choice -->|Alternative| PathB["Path B: Local Python CLI (CPU)<br/>• Run directly in terminal<br/>• Ideal for dry-run pipeline smoke tests<br/>• Flexible for headless server runs"]
```

| Pathway | Hardware | Estimated Time | Best For |
| :--- | :--- | :--- | :--- |
| **Path A: Google Colab Notebook** | Free Cloud T4 GPU | **~5 – 8 minutes** | Full dataset training, high-res confusion matrix generation |
| **Path B: Local Python Scripts** | Local CPU | **~2 – 3 hours** (or 2 mins dry-run) | Local smoke testing, backend inference verification |

1. **Path A (Google Colab Notebook — 1-Click GPU Training)**:
   - Self-contained `.ipynb` notebook.
   - Automatically clones the repo or downloads the curated subset, runs GPU training in ~6 minutes, generates confusion matrix graphs, and packages the artifacts (`model.pth`, `classes.json`, `disease_info.json`) into a `.zip` for instant drop-in to the backend.
2. **Path B (Modular Python CLI for Local & Server Execution)**:
   - Clean, modular CLI scripts (`python -m ml.train --data-dir ... --device cpu/cuda`).
   - Automatically adapts to available hardware (`cuda` if GPU present, else `cpu`).

---

## 6. Directory Structure & Code Layout

```text
HCI_project/
├── ml/
│   ├── __init__.py
│   ├── config.py              # Central hyperparameters, image dimensions, label maps
│   ├── dataset.py             # Downloader, stratified train/val/test splitter, transform pipelines
│   ├── model.py               # MobileNetV3 factory, backbone freezer, head modifier
│   ├── train.py               # Staged 2-phase training loop with checkpointing
│   ├── evaluate.py            # Accuracy, F1-score, Confusion Matrix generator
│   ├── export.py              # Export to state_dict & TorchScript (.pt)
│   ├── data/
│   │   ├── disease_info.json  # Comprehensive agronomic metadata (symptoms & treatments)
│   │   └── sample_images/     # Reference test leaves for verification
│   ├── weights/
│   │   ├── model.pth          # PyTorch model weights (populated after training)
│   │   ├── model_scripted.pt   # TorchScript compiled model
│   │   └── classes.json       # Array of 10 class names
│   ├── notebooks/
│   │   └── CropTriage_Training_Colab.ipynb # 1-click Google Colab notebook
│   └── requirements.txt       # torch, torchvision, scikit-learn, matplotlib, seaborn, tqdm
└── docs/
    └── transfer_learning_training_plan.md
```

---

## 7. Deliverables & Acceptance Criteria

| Deliverable | Acceptance Criteria | Target |
| :--- | :--- | :--- |
| **Model Accuracy** | Top-1 Test Accuracy on held-out test split | $\ge 93\%$ |
| **Macro F1-Score** | Balanced precision & recall across all 10 classes | $\ge 0.90$ |
| **Confusion Matrix** | Visual heatmap confirming low cross-disease confusion | Exported `confusion_matrix.png` |
| **Inference Latency** | Single image inference on standard CPU | $< 35\text{ ms}$ |
| **Inference Payload** | Output format matching `POST /api/predict` specification | `class_name`, `confidence`, `triage_level`, `remedies` |
| **Export Formats** | Standard state dict + self-contained TorchScript file | `model.pth`, `model_scripted.pt` |

---

## 8. Step-by-Step Implementation Sequence

1. **Phase 1: Environment & Knowledge Base Setup**
   - Create `ml/requirements.txt` with PyTorch, TorchVision, and ML evaluation tools.
   - Author `ml/data/disease_info.json` containing complete agronomic descriptions, symptoms, organic remedies, and chemical controls for all 10 classes.
2. **Phase 2: Model Architecture & Preprocessing Modules**
   - Implement `ml/config.py` with training parameters.
   - Implement `ml/model.py` with MobileNetV3 loading, backbone freezing, and custom head.
   - Implement `ml/dataset.py` with data loaders, data augmentation, and dataset fetcher.
3. **Phase 3: Training & Evaluation Scripts**
   - Implement `ml/train.py` with the two-stage training loop, loss tracking, and checkpointing.
   - Implement `ml/evaluate.py` to produce classification reports and confusion matrix plots.
   - Implement `ml/export.py` to serialize TorchScript and verify single-image inference.
4. **Phase 4: Google Colab 1-Click Notebook**
   - Create `ml/notebooks/CropTriage_Training_Colab.ipynb` to allow zero-hassle, 5-minute GPU training on free Google Colab hardware.

---

## 9. Verification & Testing Plan

### Automated Verification
1. **Model Architecture Smoke Test**:
   - Run a synthetic forward pass: `tensor = torch.randn(1, 3, 224, 224)` through `ml/model.py` and assert output shape is `(1, 10)`.
2. **Data Pipeline Test**:
   - Verify transform dimensions, normalization ranges, and batch shapes.
3. **Export Integrity Test**:
   - Load `model_scripted.pt` with a blank test tensor and verify parity with `model.pth`.

### Validation against HCI Triage Engine
- Run test images through confidence classification to ensure confidence values correctly trigger:
  - $\ge 85\% \rightarrow$ **HIGH TRUST (Green)**
  - $60\% - 84\% \rightarrow$ **MODERATE TRUST (Amber)**
  - $< 60\% \rightarrow$ **UNCERTAIN (Rose Red)**
