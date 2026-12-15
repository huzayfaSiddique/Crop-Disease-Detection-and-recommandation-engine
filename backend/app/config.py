"""
Backend configuration and security parameters.
"""
from pathlib import Path
from typing import List

# Paths
BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
MODEL_DIR = PROJECT_ROOT / "dataset_pipeline/models/v2_five_crops_plus_ood"
DISEASE_INFO_PATH = PROJECT_ROOT / "ml/data/disease_info.json"

# API Settings
API_TITLE = "CropTriage AI Diagnostic API"
API_VERSION = "1.0.0"
API_DESCRIPTION = "Human-Centered Crop Disease Identification and Calibrated Decision Support API."

# CORS Allowed Origins
CORS_ORIGINS: List[str] = [
    "http://localhost:5173",
    "http://localhost:3000",
    "http://localhost:3001",
    "http://localhost:8081",
    "http://127.0.0.1:5173",
    "http://127.0.0.1:3000",
    "http://127.0.0.1:3001",
    "http://127.0.0.1:8081",
]

# Presentation tier only. Acceptance comes from the model bundle.
HIGH_CONFIDENCE_THRESHOLD = 0.85

# Security Constraints
MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB limit
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}

# Forbidden Script Extensions (Defense against double-extension attacks e.g. shell.php.jpg)
FORBIDDEN_SCRIPT_EXTENSIONS = {
    "php", "phtml", "php3", "php4", "php5", "phps",
    "sh", "bash", "zsh", "py", "pl", "cgi",
    "exe", "bat", "cmd", "msi", "bin",
    "js", "ts", "vbs", "jar", "war", "jsp", "asp", "aspx"
}
