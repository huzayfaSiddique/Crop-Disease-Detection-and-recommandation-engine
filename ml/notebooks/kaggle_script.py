# ==============================================================================
# CropTriage v3: Research-Grade Multi-Backbone Training & Calibration Pipeline
# Designed for Kaggle GPUs (GPU T4 x 2 recommended)
#
# Key Features:
#   1. 3-Architecture Benchmark: MobileNetV3-Large vs EfficientNetV2-S vs ConvNeXt-Tiny
#   2. Stratified 70/15/15 Split + Canonical Class Normalization
#   3. Class-Weighted Label-Smoothed Loss + Real-World Lighting/Occlusion Augmentations
#   4. 2-Phase Full Differential Fine-Tuning + Cosine Annealing + Mixed Precision (FP16)
#   5. HCI Temperature Scaling + Expected Calibration Error (ECE) + Reliability Plot
#   6. Grad-CAM Visual Explainability Overlays + Automatic Winning Model Selection
# ==============================================================================

import os
import json
import time
import copy
import random
import zipfile
import shutil
from pathlib import Path

import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from PIL import Image

import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.utils.data import DataLoader, Subset
from torchvision import datasets, transforms
from torchvision.models import (
    mobilenet_v3_large,
    MobileNet_V3_Large_Weights,
    efficientnet_v2_s,
    EfficientNet_V2_S_Weights,
    convnext_tiny,
    ConvNeXt_Tiny_Weights,
)
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, confusion_matrix, accuracy_score, f1_score

# ------------------------------------------------------------------------------
# 1. Experiment Configuration (Edit here if you want to customize)
# ------------------------------------------------------------------------------
SEED = 42
MODELS_TO_TRAIN = [
    "mobilenet_v3_large",   # Fast edge baseline (~5.5M params)
    "efficientnet_v2_s",    # High-accuracy Fused-MBConv (~21.5M params)
    "convnext_tiny",        # Modernized SOTA ConvNet (~28.6M params)
]
PHASE1_EPOCHS = 4           # Head warmup with frozen backbone
PHASE2_EPOCHS = 16          # Full backbone differential fine-tuning
EARLY_STOP_PATIENCE = 5
IMAGE_SIZE = (224, 224)
IMAGENET_MEAN = [0.485, 0.456, 0.406]
IMAGENET_STD = [0.229, 0.224, 0.225]

random.seed(SEED)
np.random.seed(SEED)
torch.manual_seed(SEED)
torch.cuda.manual_seed_all(SEED)

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
num_gpus = torch.cuda.device_count() if torch.cuda.is_available() else 0
print(f"🔥 Device: {device} | GPUs available: {num_gpus}")
if torch.cuda.is_available():
    for idx in range(num_gpus):
        print(f"   ⚡ GPU {idx}: {torch.cuda.get_device_name(idx)}")
else:
    print("⚠️ Running on CPU! Enable 'GPU T4 x 2' under Settings -> Accelerator for ~10 min full benchmark.")

OUTPUT_DIR = Path("/kaggle/working/croptriage_output") if Path("/kaggle/working").exists() else Path("./croptriage_output")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# ------------------------------------------------------------------------------
# 2. Dataset Auto-Detection & Canonical Class Mapping
# ------------------------------------------------------------------------------
CANONICAL_CLASS_RULES = [
    ("bacterial_spot", "Tomato___Bacterial_spot"),
    ("early_blight", "Tomato___Early_blight"),
    ("late_blight", "Tomato___Late_blight"),
    ("leaf_mold", "Tomato___Leaf_Mold"),
    ("septoria_leaf_spot", "Tomato___Septoria_leaf_spot"),
    ("spider_mites", "Tomato___Spider_mites Two-spotted_spider_mite"),
    ("target_spot", "Tomato___Target_Spot"),
    ("yellow_leaf_curl_virus", "Tomato___Tomato_Yellow_Leaf_Curl_Virus"),
    ("mosaic_virus", "Tomato___Tomato_mosaic_virus"),
    ("healthy", "Tomato___healthy"),
]


def map_to_canonical_tomato_class(folder_name: str):
    lower = folder_name.lower()
    if "tomato" not in lower:
        return None
    for keyword, canonical in CANONICAL_CLASS_RULES:
        if keyword in lower:
            return canonical
    return None


print("\n🔍 Locating PlantVillage Tomato classes under /kaggle/input/ ...")
direct_candidates = [
    Path("/kaggle/input/plantvillage-dataset/PlantVillage"),
    Path("/kaggle/input/plantvillage-dataset/color"),
    Path("/kaggle/input/plantvillage/PlantVillage"),
    Path("/kaggle/input/plantdisease/PlantVillage/PlantVillage"),
]

found_root = None
matched_folders = []

for candidate in direct_candidates:
    if candidate.exists():
        subdirs = [d.name for d in candidate.iterdir() if d.is_dir() and map_to_canonical_tomato_class(d.name)]
        if len(subdirs) >= 5:
            found_root = candidate
            matched_folders = sorted(subdirs)
            print(f"✅ Found {len(matched_folders)} Tomato classes at: {found_root}")
            break

if not found_root:
    for root, dirs, _ in os.walk("/kaggle/input", followlinks=True):
        subdirs = [d for d in dirs if map_to_canonical_tomato_class(d)]
        if len(subdirs) >= 5:
            found_root = Path(root)
            matched_folders = sorted(subdirs)
            print(f"✅ Discovered {len(matched_folders)} Tomato classes at: {found_root}")
            break

if not found_root:
    raise AssertionError("❌ PlantVillage Tomato dataset not found! Attach 'abdallahalidev/plantvillage-dataset' via + Add Input.")

DATA_DIR = OUTPUT_DIR / "dataset"
if DATA_DIR.exists():
    shutil.rmtree(DATA_DIR)
DATA_DIR.mkdir(parents=True, exist_ok=True)

for folder_name in matched_folders:
    canonical = map_to_canonical_tomato_class(folder_name)
    src = found_root / folder_name
    dst = DATA_DIR / canonical
    if src.exists() and not dst.exists():
        try:
            os.symlink(src, dst)
        except OSError:
            shutil.copytree(src, dst)

# ------------------------------------------------------------------------------
# 3. Stratified Split (70% / 15% / 15%) & Real-World Augmentations
# ------------------------------------------------------------------------------
train_transform = transforms.Compose([
    transforms.Resize((256, 256)),
    transforms.RandomResizedCrop(IMAGE_SIZE, scale=(0.70, 1.0), ratio=(0.85, 1.15)),
    transforms.RandomHorizontalFlip(p=0.5),
    transforms.RandomVerticalFlip(p=0.5),
    transforms.RandomRotation(degrees=30),
    transforms.RandomAffine(degrees=0, translate=(0.06, 0.06)),
    transforms.ColorJitter(brightness=0.25, contrast=0.25, saturation=0.25, hue=0.05),
    transforms.ToTensor(),
    transforms.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD),
    transforms.RandomErasing(p=0.15, scale=(0.02, 0.10)),
])

val_transform = transforms.Compose([
    transforms.Resize((256, 256)),
    transforms.CenterCrop(IMAGE_SIZE),
    transforms.ToTensor(),
    transforms.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD),
])

train_base = datasets.ImageFolder(root=str(DATA_DIR), transform=train_transform)
eval_base = datasets.ImageFolder(root=str(DATA_DIR), transform=val_transform)

classes = train_base.classes
clean_names = [c.replace("Tomato___", "").replace("Tomato__", "").replace("Tomato_", "") for c in classes]
with open(OUTPUT_DIR / "classes.json", "w") as f:
    json.dump(classes, f, indent=2)

all_indices = np.arange(len(train_base))
all_targets = np.array(train_base.targets)

train_idx, temp_idx, _, temp_targets = train_test_split(
    all_indices, all_targets, test_size=0.30, stratify=all_targets, random_state=SEED
)
val_idx, test_idx = train_test_split(
    temp_idx, test_size=0.50, stratify=temp_targets, random_state=SEED
)

train_subset = Subset(train_base, train_idx)
val_subset = Subset(eval_base, val_idx)
test_subset = Subset(eval_base, test_idx)

BATCH_SIZE = 64 * max(1, num_gpus) if torch.cuda.is_available() else 32
NUM_WORKERS = 4 if torch.cuda.is_available() else 2

train_loader = DataLoader(
    train_subset, batch_size=BATCH_SIZE, shuffle=True,
    num_workers=NUM_WORKERS, pin_memory=True, persistent_workers=(NUM_WORKERS > 0)
)
val_loader = DataLoader(
    val_subset, batch_size=BATCH_SIZE, shuffle=False,
    num_workers=NUM_WORKERS, pin_memory=True, persistent_workers=(NUM_WORKERS > 0)
)
test_loader = DataLoader(
    test_subset, batch_size=BATCH_SIZE, shuffle=False,
    num_workers=NUM_WORKERS, pin_memory=True, persistent_workers=(NUM_WORKERS > 0)
)

print(f"📊 Stratified Split -> {len(train_idx)} Train | {len(val_idx)} Val | {len(test_idx)} Test ({len(classes)} classes)")

train_targets = all_targets[train_idx]
class_counts = np.bincount(train_targets, minlength=len(classes))
inv_sqrt_weights = 1.0 / np.sqrt(np.maximum(class_counts, 1))
inv_sqrt_weights = inv_sqrt_weights / inv_sqrt_weights.mean()
class_weights_tensor = torch.tensor(inv_sqrt_weights, dtype=torch.float32, device=device)

# ------------------------------------------------------------------------------
# 4. Model Factory, Temperature Calibration & ECE Utilities
# ------------------------------------------------------------------------------
class TempScaledModel(nn.Module):
    def __init__(self, backbone: nn.Module, temperature: float = 1.0):
        super().__init__()
        self.backbone = backbone
        self.temperature = nn.Parameter(torch.ones(1) * float(temperature))

    def forward(self, x):
        return self.backbone(x) / self.temperature.clamp(min=0.05)


def build_backbone(arch: str, num_classes: int):
    if arch == "mobilenet_v3_large":
        m = mobilenet_v3_large(weights=MobileNet_V3_Large_Weights.DEFAULT)
        in_f = m.classifier[0].in_features
        m.classifier = nn.Sequential(
            nn.Linear(in_f, 512),
            nn.Hardswish(),
            nn.Dropout(p=0.3),
            nn.Linear(512, num_classes),
        )
        return m

    if arch == "efficientnet_v2_s":
        m = efficientnet_v2_s(weights=EfficientNet_V2_S_Weights.DEFAULT)
        in_f = m.classifier[1].in_features
        m.classifier = nn.Sequential(
            nn.Dropout(p=0.3),
            nn.Linear(in_f, 512),
            nn.SiLU(),
            nn.Dropout(p=0.2),
            nn.Linear(512, num_classes),
        )
        return m

    if arch == "convnext_tiny":
        m = convnext_tiny(weights=ConvNeXt_Tiny_Weights.DEFAULT)
        in_f = m.classifier[2].in_features
        m.classifier[2] = nn.Sequential(
            nn.Dropout(p=0.3),
            nn.Linear(in_f, num_classes),
        )
        return m

    raise ValueError(f"Unknown architecture: {arch}")


def compute_ece(probs: np.ndarray, labels: np.ndarray, n_bins: int = 15) -> float:
    confidences = probs.max(axis=1)
    predictions = probs.argmax(axis=1)
    accuracies = (predictions == labels).astype(np.float32)

    bin_boundaries = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    for i in range(n_bins):
        lo, hi = bin_boundaries[i], bin_boundaries[i + 1]
        mask = (confidences > lo) & (confidences <= hi) if i > 0 else (confidences >= lo) & (confidences <= hi)
        if mask.any():
            bin_acc = accuracies[mask].mean()
            bin_conf = confidences[mask].mean()
            ece += (mask.mean()) * abs(bin_acc - bin_conf)
    return float(ece)


def fit_temperature(val_logits: torch.Tensor, val_labels: torch.Tensor) -> float:
    temp = nn.Parameter(torch.ones(1, device=val_logits.device))
    optimizer = torch.optim.LBFGS([temp], lr=0.01, max_iter=100)
    nll = nn.CrossEntropyLoss()

    def eval_nll():
        optimizer.zero_grad()
        loss = nll(val_logits / temp.clamp(min=0.05), val_labels)
        loss.backward()
        return loss

    optimizer.step(eval_nll)
    return float(temp.clamp(min=0.05, max=5.0).item())


def collect_logits(m, loader):
    m.eval()
    logits_list, labels_list = [], []
    use_amp = torch.cuda.is_available()
    with torch.no_grad():
        for imgs, lbls in loader:
            imgs = imgs.to(device, non_blocking=True)
            with torch.amp.autocast("cuda", enabled=use_amp):
                outs = m(imgs)
            logits_list.append(outs.float().cpu())
            labels_list.append(lbls.cpu())
    return torch.cat(logits_list, dim=0), torch.cat(labels_list, dim=0)


# ------------------------------------------------------------------------------
# 5. Staged Training & Benchmarking Engine
# ------------------------------------------------------------------------------
criterion = nn.CrossEntropyLoss(weight=class_weights_tensor, label_smoothing=0.05)
use_amp = torch.cuda.is_available()


def run_epoch(m, loader, optimizer=None, scaler=None):
    is_train = optimizer is not None
    m.train() if is_train else m.eval()
    running_loss, y_true, y_pred = 0.0, [], []

    ctx = torch.enable_grad() if is_train else torch.no_grad()
    with ctx:
        for imgs, lbls in loader:
            imgs, lbls = imgs.to(device, non_blocking=True), lbls.to(device, non_blocking=True)
            if is_train:
                optimizer.zero_grad(set_to_none=True)

            with torch.amp.autocast("cuda", enabled=use_amp):
                outs = m(imgs)
                loss = criterion(outs, lbls)

            if is_train:
                scaler.scale(loss).backward()
                scaler.unscale_(optimizer)
                torch.nn.utils.clip_grad_norm_(m.parameters(), max_norm=1.0)
                scaler.step(optimizer)
                scaler.update()

            running_loss += loss.item() * imgs.size(0)
            y_true.extend(lbls.cpu().numpy())
            y_pred.extend(outs.argmax(1).cpu().numpy())

    avg_loss = running_loss / len(y_true)
    acc = accuracy_score(y_true, y_pred)
    macro_f1 = f1_score(y_true, y_pred, average="macro")
    return avg_loss, acc, macro_f1


def train_and_evaluate_backbone(arch: str):
    print("\n" + "#" * 70)
    print(f"🚀 BENCHMARKING ARCHITECTURE: {arch.upper()}")
    print("#" * 70)

    raw_model = build_backbone(arch, len(classes)).to(device)
    model = nn.DataParallel(raw_model) if num_gpus > 1 else raw_model
    scaler = torch.amp.GradScaler("cuda", enabled=use_amp)

    ckpt_path = OUTPUT_DIR / f"{arch}_best.pth"
    history = {"train_loss": [], "train_acc": [], "val_loss": [], "val_acc": [], "val_f1": []}
    best_score = -1.0
    best_val_loss = float("inf")

    # Phase 1: Frozen backbone
    print(f"📌 [{arch}] Phase 1: Classifier Head Warmup ({PHASE1_EPOCHS} epochs)")
    for p in raw_model.features.parameters():
        p.requires_grad = False
    for p in raw_model.classifier.parameters():
        p.requires_grad = True

    opt1 = torch.optim.AdamW(raw_model.classifier.parameters(), lr=1e-3, weight_decay=1e-4)
    for epoch in range(1, PHASE1_EPOCHS + 1):
        t0 = time.time()
        tl, ta, _ = run_epoch(model, train_loader, opt1, scaler)
        vl, va, vf1 = run_epoch(model, val_loader)
        history["train_loss"].append(tl); history["train_acc"].append(ta)
        history["val_loss"].append(vl); history["val_acc"].append(va); history["val_f1"].append(vf1)
        print(f"  P1 [{epoch:02d}/{PHASE1_EPOCHS}] ({time.time()-t0:4.1f}s) | Train Acc: {ta*100:5.2f}% | Val Acc: {va*100:5.2f}%, Macro-F1: {vf1*100:5.2f}%")
        if vf1 > best_score or (vf1 == best_score and vl < best_val_loss):
            best_score, best_val_loss = vf1, vl
            torch.save(raw_model.state_dict(), ckpt_path)

    # Phase 2: Full backbone differential fine-tuning
    print(f"📌 [{arch}] Phase 2: Full Differential Fine-Tuning (up to {PHASE2_EPOCHS} epochs)")
    for p in raw_model.features.parameters():
        p.requires_grad = True

    mid = len(raw_model.features) // 2
    opt2 = torch.optim.AdamW([
        {"params": raw_model.features[:mid].parameters(), "lr": 5e-5},
        {"params": raw_model.features[mid:].parameters(), "lr": 2e-4},
        {"params": raw_model.classifier.parameters(), "lr": 5e-4},
    ], weight_decay=1e-4)
    sched2 = torch.optim.lr_scheduler.CosineAnnealingLR(opt2, T_max=PHASE2_EPOCHS, eta_min=1e-6)
    no_improve = 0

    for epoch in range(1, PHASE2_EPOCHS + 1):
        t0 = time.time()
        tl, ta, _ = run_epoch(model, train_loader, opt2, scaler)
        vl, va, vf1 = run_epoch(model, val_loader)
        sched2.step()
        history["train_loss"].append(tl); history["train_acc"].append(ta)
        history["val_loss"].append(vl); history["val_acc"].append(va); history["val_f1"].append(vf1)

        marker = ""
        if vf1 > best_score or (vf1 == best_score and vl < best_val_loss):
            best_score, best_val_loss = vf1, vl
            torch.save(raw_model.state_dict(), ckpt_path)
            no_improve = 0
            marker = f" ★ Best F1: {best_score*100:.2f}%"
        else:
            no_improve += 1

        print(f"  P2 [{epoch:02d}/{PHASE2_EPOCHS}] ({time.time()-t0:4.1f}s) | Train Acc: {ta*100:5.2f}% | Val Acc: {va*100:5.2f}%, Macro-F1: {vf1*100:5.2f}%{marker}")
        if no_improve >= EARLY_STOP_PATIENCE:
            print(f"  ⏹️ Early stopping triggered ({EARLY_STOP_PATIENCE} epochs without improvement).")
            break

    # Load best weights for calibration & evaluation
    best_backbone = build_backbone(arch, len(classes)).to(device)
    best_backbone.load_state_dict(torch.load(ckpt_path, map_location=device))
    best_backbone.eval()

    # Temperature Scaling on Validation Logits
    val_logits, val_labels = collect_logits(best_backbone, val_loader)
    test_logits, test_labels = collect_logits(best_backbone, test_loader)

    raw_test_probs = F.softmax(test_logits, dim=1).numpy()
    ece_before = compute_ece(raw_test_probs, test_labels.numpy())

    optimal_temp = fit_temperature(val_logits, val_labels)
    cal_test_probs = F.softmax(test_logits / optimal_temp, dim=1).numpy()
    ece_after = compute_ece(cal_test_probs, test_labels.numpy())

    # TTA evaluation on Test Set
    tta_probs_list = []
    with torch.no_grad():
        for imgs, _ in test_loader:
            imgs = imgs.to(device, non_blocking=True)
            with torch.amp.autocast("cuda", enabled=use_amp):
                p1 = F.softmax(best_backbone(imgs) / optimal_temp, dim=1)
                p2 = F.softmax(best_backbone(torch.flip(imgs, dims=[3])) / optimal_temp, dim=1)
                tta_probs_list.append((0.5 * (p1 + p2)).cpu().numpy())
    tta_probs = np.concatenate(tta_probs_list, axis=0)

    y_true_np = test_labels.numpy()
    y_pred_np = cal_test_probs.argmax(axis=1)
    y_pred_tta_np = tta_probs.argmax(axis=1)

    std_acc = float(accuracy_score(y_true_np, y_pred_np))
    tta_acc = float(accuracy_score(y_true_np, y_pred_tta_np))
    macro_f1 = float(f1_score(y_true_np, y_pred_np, average="macro"))
    weighted_f1 = float(f1_score(y_true_np, y_pred_np, average="weighted"))

    # Benchmark CPU latency on 20 single-image passes
    cpu_model = copy.deepcopy(best_backbone).to("cpu").eval()
    dummy = torch.randn(1, 3, *IMAGE_SIZE)
    with torch.no_grad():
        for _ in range(5):
            _ = cpu_model(dummy)
        t_start = time.perf_counter()
        for _ in range(20):
            _ = cpu_model(dummy)
        cpu_ms = ((time.perf_counter() - t_start) / 20.0) * 1000.0

    params_m = sum(p.numel() for p in best_backbone.parameters()) / 1e6
    print(f"\n✅ [{arch}] Test Acc: {std_acc*100:.2f}% | TTA Acc: {tta_acc*100:.2f}% | Macro-F1: {macro_f1*100:.2f}%")
    print(f"   Calibration ECE: {ece_before:.4f} -> {ece_after:.4f} (Temp T={optimal_temp:.3f}) | CPU Latency: {cpu_ms:.1f} ms")

    return {
        "architecture": arch,
        "params_millions": round(params_m, 2),
        "test_accuracy": std_acc,
        "tta_accuracy": tta_acc,
        "macro_f1": macro_f1,
        "weighted_f1": weighted_f1,
        "ece_before": ece_before,
        "ece_after": ece_after,
        "temperature": optimal_temp,
        "cpu_latency_ms": round(cpu_ms, 2),
        "history": history,
        "ckpt_path": str(ckpt_path),
        "y_true": y_true_np,
        "y_pred": y_pred_np,
        "raw_test_probs": raw_test_probs,
        "cal_test_probs": cal_test_probs,
    }


# Run benchmark across all selected architectures
results = [train_and_evaluate_backbone(arch) for arch in MODELS_TO_TRAIN]

# Pick winning model by Macro-F1 (tie-break by Test Accuracy)
winner = max(results, key=lambda r: (r["macro_f1"], r["test_accuracy"]))
print("\n" + "=" * 70)
print(f"🏆 WINNING MODEL: {winner['architecture'].upper()}")
print(f"   Test Accuracy: {winner['test_accuracy']*100:.2f}% | TTA: {winner['tta_accuracy']*100:.2f}% | Macro-F1: {winner['macro_f1']*100:.2f}%")
print("=" * 70)

# ------------------------------------------------------------------------------
# 6. Export Artifacts for Winning Model (TorchScript, StateDict, ONNX, Plots)
# ------------------------------------------------------------------------------
best_arch = winner["architecture"]
best_backbone = build_backbone(best_arch, len(classes)).to("cpu")
best_backbone.load_state_dict(torch.load(winner["ckpt_path"], map_location="cpu"))
best_backbone.eval()

# Save unified checkpoint dict
BEST_MODEL_PATH = OUTPUT_DIR / "model.pth"
torch.save({
    "architecture": best_arch,
    "temperature": winner["temperature"],
    "classes": classes,
    "state_dict": best_backbone.state_dict(),
}, BEST_MODEL_PATH)

# Wrap with Temperature Scaling and compile TorchScript (.pt)
calibrated_model = TempScaledModel(best_backbone, temperature=winner["temperature"]).eval()
example_tensor = torch.randn(1, 3, *IMAGE_SIZE)
traced_model = torch.jit.trace(calibrated_model, example_tensor)
SCRIPTED_PATH = OUTPUT_DIR / "model_scripted.pt"
traced_model.save(str(SCRIPTED_PATH))
model_size_mb = SCRIPTED_PATH.stat().st_size / (1024 * 1024)
print(f"📦 Exported calibrated TorchScript model ({model_size_mb:.2f} MB): {SCRIPTED_PATH}")

# Optional ONNX export (if onnx package available)
ONNX_PATH = OUTPUT_DIR / "model.onnx"
onnx_exported = False
try:
    torch.onnx.export(
        calibrated_model, example_tensor, str(ONNX_PATH),
        input_names=["image"], output_names=["logits"],
        dynamic_axes={"image": {0: "batch_size"}, "logits": {0: "batch_size"}},
        opset_version=14,
    )
    onnx_exported = True
    print(f"📦 Exported ONNX model: {ONNX_PATH}")
except Exception as e:
    print(f"ℹ️ Skipping optional ONNX export ({e})")

# Save classification_report.json & benchmark_summary.json
report_dict = classification_report(
    winner["y_true"], winner["y_pred"], target_names=clean_names, output_dict=True
)
report_dict["tta_accuracy"] = winner["tta_accuracy"]
report_dict["architecture"] = best_arch
report_dict["temperature"] = winner["temperature"]
report_dict["ece_after_calibration"] = winner["ece_after"]
with open(OUTPUT_DIR / "classification_report.json", "w") as f:
    json.dump(report_dict, f, indent=2)

summary_rows = [
    {
        "architecture": r["architecture"],
        "params_millions": r["params_millions"],
        "test_accuracy": round(r["test_accuracy"], 4),
        "tta_accuracy": round(r["tta_accuracy"], 4),
        "macro_f1": round(r["macro_f1"], 4),
        "weighted_f1": round(r["weighted_f1"], 4),
        "ece_before": round(r["ece_before"], 4),
        "ece_after": round(r["ece_after"], 4),
        "temperature": round(r["temperature"], 4),
        "cpu_latency_ms": r["cpu_latency_ms"],
        "is_winner": r["architecture"] == best_arch,
    }
    for r in results
]
with open(OUTPUT_DIR / "benchmark_summary.json", "w") as f:
    json.dump(summary_rows, f, indent=2)

# Plot 1: Model Comparison Chart
fig, ax1 = plt.subplots(figsize=(10, 5))
names = [r["architecture"] for r in results]
x = np.arange(len(names))
w = 0.25
ax1.bar(x - w, [r["test_accuracy"] * 100 for r in results], width=w, label="Test Accuracy (%)")
ax1.bar(x, [r["tta_accuracy"] * 100 for r in results], width=w, label="TTA Accuracy (%)")
ax1.bar(x + w, [r["macro_f1"] * 100 for r in results], width=w, label="Macro F1 (%)")
ax1.set_ylim(max(75, min(r["macro_f1"] * 100 for r in results) - 5), 100.5)
ax1.set_xticks(x)
ax1.set_xticklabels(names)
ax1.set_ylabel("Score (%)")
ax1.set_title("CropTriage Architecture Benchmark (Stratified Held-Out Test Set)")
ax1.legend(loc="lower right")
ax1.grid(axis="y", alpha=0.3)
plt.tight_layout()
plt.savefig(OUTPUT_DIR / "model_comparison.png", dpi=300)
plt.close()

# Plot 2: Training Curves for Winning Model
hist = winner["history"]
ep = range(1, len(hist["train_acc"]) + 1)
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5))
ax1.plot(ep, [a * 100 for a in hist["train_acc"]], label="Train Acc", marker="o", markersize=3)
ax1.plot(ep, [a * 100 for a in hist["val_acc"]], label="Val Acc", marker="o", markersize=3)
ax1.axvline(x=PHASE1_EPOCHS + 0.5, color="gray", linestyle="--", label="Unfreeze Full Backbone")
ax1.set_title(f"{best_arch}: Accuracy Curve")
ax1.set_xlabel("Epoch"); ax1.set_ylabel("Accuracy (%)"); ax1.legend(); ax1.grid(alpha=0.3)

ax2.plot(ep, hist["train_loss"], label="Train Loss", marker="o", markersize=3)
ax2.plot(ep, hist["val_loss"], label="Val Loss", marker="o", markersize=3)
ax2.axvline(x=PHASE1_EPOCHS + 0.5, color="gray", linestyle="--", label="Unfreeze Full Backbone")
ax2.set_title(f"{best_arch}: Loss Curve")
ax2.set_xlabel("Epoch"); ax2.set_ylabel("Loss"); ax2.legend(); ax2.grid(alpha=0.3)
plt.tight_layout()
plt.savefig(OUTPUT_DIR / "training_curves.png", dpi=300)
plt.close()

# Plot 3: Confusion Matrix
cm = confusion_matrix(winner["y_true"], winner["y_pred"])
plt.figure(figsize=(10, 8))
sns.heatmap(cm, annot=True, fmt="d", cmap="Greens", xticklabels=clean_names, yticklabels=clean_names)
plt.title(f"CropTriage ({best_arch}): Test Confusion Matrix ({winner['test_accuracy']*100:.2f}% Acc)")
plt.xlabel("Predicted Disease"); plt.ylabel("Actual Disease")
plt.xticks(rotation=45, ha="right"); plt.tight_layout()
plt.savefig(OUTPUT_DIR / "confusion_matrix.png", dpi=300)
plt.close()

# Plot 4: HCI Confidence Reliability Diagram (Before vs After Calibration)
def reliability_bins(probs, labels, n_bins=10):
    confs = probs.max(axis=1)
    accs = (probs.argmax(axis=1) == labels).astype(np.float32)
    edges = np.linspace(0, 1, n_bins + 1)
    bx, by = [], []
    for i in range(n_bins):
        m = (confs > edges[i]) & (confs <= edges[i + 1]) if i > 0 else (confs >= edges[i]) & (confs <= edges[i + 1])
        if m.any():
            bx.append(confs[m].mean())
            by.append(accs[m].mean())
    return bx, by

bx_raw, by_raw = reliability_bins(winner["raw_test_probs"], winner["y_true"])
bx_cal, by_cal = reliability_bins(winner["cal_test_probs"], winner["y_true"])
plt.figure(figsize=(6.5, 6))
plt.plot([0, 1], [0, 1], "k--", label="Perfect Calibration")
plt.plot(bx_raw, by_raw, "o-", label=f"Uncalibrated (ECE={winner['ece_before']:.4f})")
plt.plot(bx_cal, by_cal, "s-", label=f"Temp Scaled T={winner['temperature']:.2f} (ECE={winner['ece_after']:.4f})")
plt.xlabel("Predicted Confidence"); plt.ylabel("Empirical Accuracy")
plt.title("HCI Confidence Reliability Diagram")
plt.legend(); plt.grid(alpha=0.3); plt.tight_layout()
plt.savefig(OUTPUT_DIR / "calibration_curve.png", dpi=300)
plt.close()

# Plot 5: Grad-CAM Explainability Overlays on 6 Distinct Test Classes
def generate_gradcam_grid():
    target_layer = best_backbone.features[-1]
    activations, gradients = [], []

    def fwd_hook(_, __, output):
        activations.append(output.detach())

    def bwd_hook(_, __, grad_output):
        gradients.append(grad_output[0].detach())

    h1 = target_layer.register_forward_hook(fwd_hook)
    h2 = target_layer.register_full_backward_hook(bwd_hook)

    # Pick up to 6 distinct classes from test set
    picked_indices = []
    seen_cls = set()
    for ds_idx in test_idx:
        _, lbl = eval_base.samples[ds_idx]
        if lbl not in seen_cls:
            seen_cls.add(lbl)
            picked_indices.append((ds_idx, lbl))
        if len(picked_indices) == 6:
            break

    fig, axes = plt.subplots(2, 6, figsize=(18, 6.5))
    inv_mean = np.array(IMAGENET_MEAN)
    inv_std = np.array(IMAGENET_STD)

    for col, (ds_idx, true_lbl) in enumerate(picked_indices):
        img_tensor, _ = eval_base[ds_idx]
        inp = img_tensor.unsqueeze(0).requires_grad_(True)

        activations.clear(); gradients.clear()
        logits = calibrated_model(inp)
        pred_cls = logits.argmax(1).item()
        conf_val = F.softmax(logits, dim=1)[0, pred_cls].item() * 100

        calibrated_model.zero_grad()
        logits[0, pred_cls].backward()

        act = activations[0][0]
        grad = gradients[0][0]
        weights = grad.mean(dim=(1, 2), keepdim=True)
        cam = torch.relu((weights * act).sum(dim=0)).numpy()
        cam = (cam - cam.min()) / (cam.max() - cam.min() + 1e-8)
        cam_resized = np.array(Image.fromarray((cam * 255).astype(np.uint8)).resize(IMAGE_SIZE, Image.BILINEAR)) / 255.0

        orig_np = np.clip(img_tensor.permute(1, 2, 0).numpy() * inv_std + inv_mean, 0, 1)
        heatmap = plt.cm.jet(cam_resized)[..., :3]
        overlay = np.clip(0.58 * orig_np + 0.42 * heatmap, 0, 1)

        axes[0, col].imshow(orig_np)
        axes[0, col].set_title(f"True: {clean_names[true_lbl][:18]}", fontsize=9)
        axes[0, col].axis("off")

        axes[1, col].imshow(overlay)
        axes[1, col].set_title(f"Pred: {clean_names[pred_cls][:16]}\n({conf_val:.1f}%)", fontsize=9)
        axes[1, col].axis("off")

    h1.remove(); h2.remove()
    plt.suptitle(f"Grad-CAM Visual Explanations ({best_arch})", fontsize=13, y=1.02)
    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / "gradcam_explanations.png", dpi=300, bbox_inches="tight")
    plt.close()

generate_gradcam_grid()
print("🔎 Saved gradcam_explanations.png!")

# Auto-generate MODEL_CARD.md for team handoff
model_card_lines = [
    "# CropTriage Model Card & Benchmark Report",
    "",
    f"- **Selected Winning Model**: `{best_arch}`",
    f"- **Test Accuracy (Standard)**: **{winner['test_accuracy']*100:.2f}%**",
    f"- **Test Accuracy (TTA)**: **{winner['tta_accuracy']*100:.2f}%**",
    f"- **Macro F1-Score**: **{winner['macro_f1']*100:.2f}%**",
    f"- **Calibration ECE (Before -> After Temp Scaling)**: `{winner['ece_before']:.4f}` -> `{winner['ece_after']:.4f}` (`T = {winner['temperature']:.3f}`)",
    f"- **CPU Latency (Single Image)**: `{winner['cpu_latency_ms']} ms`",
    f"- **TorchScript Bundle Size**: `{model_size_mb:.2f} MB`",
    "",
    "## Architecture Benchmark Comparison",
    "",
    "| Architecture | Params (M) | Test Acc | TTA Acc | Macro F1 | ECE (Calibrated) | CPU Latency |",
    "| :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
]
for r in results:
    star = " (Winner)" if r["architecture"] == best_arch else ""
    model_card_lines.append(
        f"| `{r['architecture']}`{star} | {r['params_millions']}M | {r['test_accuracy']*100:.2f}% | "
        f"{r['tta_accuracy']*100:.2f}% | {r['macro_f1']*100:.2f}% | {r['ece_after']:.4f} | {r['cpu_latency_ms']} ms |"
    )
(OUTPUT_DIR / "MODEL_CARD.md").write_text("\n".join(model_card_lines))

# ------------------------------------------------------------------------------
# 7. Package All Artifacts into CropTriage_Weights.zip
# ------------------------------------------------------------------------------
ZIP_PATH = Path("/kaggle/working/CropTriage_Weights.zip") if Path("/kaggle/working").exists() else Path("./CropTriage_Weights.zip")
files_to_zip = [
    (BEST_MODEL_PATH, "model.pth"),
    (SCRIPTED_PATH, "model_scripted.pt"),
    (OUTPUT_DIR / "classes.json", "classes.json"),
    (OUTPUT_DIR / "classification_report.json", "classification_report.json"),
    (OUTPUT_DIR / "benchmark_summary.json", "benchmark_summary.json"),
    (OUTPUT_DIR / "model_comparison.png", "model_comparison.png"),
    (OUTPUT_DIR / "training_curves.png", "training_curves.png"),
    (OUTPUT_DIR / "confusion_matrix.png", "confusion_matrix.png"),
    (OUTPUT_DIR / "calibration_curve.png", "calibration_curve.png"),
    (OUTPUT_DIR / "gradcam_explanations.png", "gradcam_explanations.png"),
    (OUTPUT_DIR / "MODEL_CARD.md", "MODEL_CARD.md"),
]
if onnx_exported:
    files_to_zip.append((ONNX_PATH, "model.onnx"))

with zipfile.ZipFile(ZIP_PATH, "w", zipfile.ZIP_DEFLATED) as zipf:
    for src_path, arc_name in files_to_zip:
        if src_path.exists():
            zipf.write(src_path, arcname=arc_name)

print("\n" + "*" * 68)
print(f"🏆 ALL RESEARCH & PRODUCTION ARTIFACTS PACKAGED TO: {ZIP_PATH}")
print(f"   Winner: {best_arch} | Test Acc: {winner['test_accuracy']*100:.2f}% | Macro F1: {winner['macro_f1']*100:.2f}%")
print("*" * 68)
