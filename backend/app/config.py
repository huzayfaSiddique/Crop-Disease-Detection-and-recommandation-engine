"""
Backend configuration and security parameters.
"""
from pathlib import Path
from typing import List

# Paths
BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
ML_DIR = PROJECT_ROOT / "ml"
WEIGHTS_DIR = ML_DIR / "weights"
DATA_DIR = ML_DIR / "data"

MODEL_SCRIPTED_PATH = WEIGHTS_DIR / "model_scripted.pt"
MODEL_STATE_PATH = WEIGHTS_DIR / "model.pth"
CLASSES_PATH = WEIGHTS_DIR / "classes.json"
DISEASE_INFO_PATH = DATA_DIR / "disease_info.json"

# API Settings
API_TITLE = "CropTriage AI Diagnostic API"
API_VERSION = "1.0.0"
API_DESCRIPTION = "Human-Centered Crop Disease Identification and Calibrated Decision Support API."

# CORS Allowed Origins
CORS_ORIGINS: List[str] = [
    "http://localhost:5173",
    "http://localhost:3000",
    "http://127.0.0.1:5173",
    "http://127.0.0.1:3000"
]

# Image Preprocessing Constants (ImageNet standards)
IMAGE_SIZE = (224, 224)
IMAGENET_MEAN = [0.485, 0.456, 0.406]
IMAGENET_STD = [0.229, 0.224, 0.225]

# HCI Confidence Calibration Thresholds
HIGH_CONFIDENCE_THRESHOLD = 0.85     # Green: Definitive diagnosis & full remedies
MODERATE_CONFIDENCE_THRESHOLD = 0.60 # Yellow: Probable diagnosis, verify visible symptoms
                                    # Below 0.60 = Red: Uncertain, lock treatments & guide retake

# Security Constraints
MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB limit
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_MIME_TYPES = {"image/jpeg", "image/png", "image/webp"}

# Forbidden Script Extensions (Defense against double-extension attacks e.g. shell.php.jpg)
FORBIDDEN_SCRIPT_EXTENSIONS = {
    "php", "phtml", "php3", "php4", "php5", "phps",
    "sh", "bash", "zsh", "py", "pl", "cgi",
    "exe", "bat", "cmd", "msi", "bin",
    "js", "ts", "vbs", "jar", "war", "jsp", "asp", "aspx"
}
