"""
Configuration settings and hyperparameters for CropTriage Transfer Learning pipeline.
"""
from pathlib import Path

# Paths
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
WEIGHTS_DIR = BASE_DIR / "weights"

MODEL_SAVE_PATH = WEIGHTS_DIR / "model.pth"
SCRIPTED_MODEL_PATH = WEIGHTS_DIR / "model_scripted.pt"
CLASSES_PATH = WEIGHTS_DIR / "classes.json"
DISEASE_INFO_PATH = DATA_DIR / "disease_info.json"

# Image settings
IMAGE_SIZE = (224, 224)
INPUT_CHANNELS = 3

# Normalization constants (Standard ImageNet)
IMAGENET_MEAN = [0.485, 0.456, 0.406]
IMAGENET_STD = [0.229, 0.224, 0.225]

# Curated 10-Class PlantVillage Tomato list
TARGET_CLASSES = [
    "Tomato___Bacterial_spot",
    "Tomato___Early_blight",
    "Tomato___Late_blight",
    "Tomato___Leaf_Mold",
    "Tomato___Septoria_leaf_spot",
    "Tomato___Spider_mites Two-spotted_spider_mite",
    "Tomato___Target_Spot",
    "Tomato___Tomato_Yellow_Leaf_Curl_Virus",
    "Tomato___Tomato_mosaic_virus",
    "Tomato___healthy"
]
NUM_CLASSES = len(TARGET_CLASSES)

# Staged Transfer Learning Hyperparameters
BATCH_SIZE = 32
NUM_WORKERS = 2

# Phase 1: Train newly attached classifier head with frozen backbone
PHASE1_EPOCHS = 5
PHASE1_LR = 1e-3

# Phase 2: Fine-tune top layers of backbone with lower learning rate
PHASE2_EPOCHS = 10
PHASE2_LR = 1e-4

WEIGHT_DECAY = 1e-4
LABEL_SMOOTHING = 0.05

# Confidence Calibration Thresholds (HCI States)
HIGH_CONFIDENCE_THRESHOLD = 0.85     # Green: High trust, direct diagnosis & treatment
MODERATE_CONFIDENCE_THRESHOLD = 0.60 # Yellow: Probable diagnosis, symptom verification advised
                                    # Below 0.60 = Red: Uncertain, ask user to retake photo
