# ==============================================================================
# CropTriage: Transfer Learning Training Pipeline for Kaggle / Colab
# Model: MobileNetV3-Small (Pretrained on ImageNet)
# Target: 10 Tomato Disease Classes (PlantVillage)
# ==============================================================================

import os
import json
import time
import zipfile
import shutil
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from tqdm import tqdm
from PIL import Image

import torch
import torch.nn as nn
from torch.utils.data import DataLoader, random_split
from torchvision import datasets, transforms
from torchvision.models import mobilenet_v3_small, MobileNet_V3_Small_Weights
from sklearn.metrics import classification_report, confusion_matrix

# ------------------------------------------------------------------------------
# 1. Hardware & Environment Setup
# ------------------------------------------------------------------------------
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
print(f"🔥 Running on device: {device}")
if torch.cuda.is_available():
    print(f"⚡ GPU: {torch.cuda.get_device_name(0)}")
else:
    print("⚠️ Running on CPU. For fast training, enable 'GPU T4 x 2' under Settings -> Accelerator.")

OUTPUT_DIR = Path("/kaggle/working/croptriage_output") if Path("/kaggle/working").exists() else Path("./croptriage_output")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# ------------------------------------------------------------------------------
# 2. Dataset Auto-Detection (Finds PlantVillage Tomato Classes)
# ------------------------------------------------------------------------------
print("\n🔍 Searching for Tomato folders under /kaggle/input/ ...")

direct_candidates = [
    Path("/kaggle/input/plantvillage-dataset/PlantVillage"),
    Path("/kaggle/input/plantvillage-dataset/color"),
    Path("/kaggle/input/plantvillage/PlantVillage"),
    Path("/kaggle/input/plantdisease/PlantVillage/PlantVillage")
]

found_root = None
selected_classes = []

for candidate in direct_candidates:
    if candidate.exists():
        subdirs = [d.name for d in candidate.iterdir() if d.is_dir() and "tomato" in d.name.lower()]
        if len(subdirs) >= 5:
            found_root = candidate
            selected_classes = sorted(subdirs)
            print(f"✅ Directly found {len(selected_classes)} Tomato classes at: {found_root}")
            break

# If not found directly, walk with followlinks=True (crucial for Kaggle symlinked mounts)
if not found_root:
    for root, dirs, _ in os.walk("/kaggle/input", followlinks=True):
        tomato_dirs = [d for d in dirs if "tomato" in d.lower()]
        if len(tomato_dirs) >= 5:
            found_root = Path(root)
            selected_classes = sorted(tomato_dirs)
            print(f"✅ Discovered {len(selected_classes)} Tomato classes at: {found_root}")
            break

if not found_root:
    print("Listing directories found:")
    for root, dirs, _ in os.walk("/kaggle/input", followlinks=True):
        if dirs:
            print(f"  {root} -> {dirs[:5]}")
    raise AssertionError("Could not find Tomato folders. Please check your Kaggle Input path.")

print(f"Selected classes: {selected_classes}")

# Prepare a clean workspace folder containing ONLY the 10 tomato classes (using symlinks for speed)
DATA_DIR = OUTPUT_DIR / "dataset"
DATA_DIR.mkdir(parents=True, exist_ok=True)
for c in selected_classes:
    src = found_root / c
    dst = DATA_DIR / c
    if src.exists() and not dst.exists():
        try:
            os.symlink(src, dst)
        except OSError:
            shutil.copytree(src, dst)

print(f"📁 Curated dataset ready with {len(list(DATA_DIR.iterdir()))} classes.")

# ------------------------------------------------------------------------------
# 3. Data Transforms & Loaders
# ------------------------------------------------------------------------------
IMAGE_SIZE = (224, 224)
IMAGENET_MEAN = [0.485, 0.456, 0.406]
IMAGENET_STD = [0.229, 0.224, 0.225]

train_transform = transforms.Compose([
    transforms.Resize((256, 256)),
    transforms.RandomResizedCrop(IMAGE_SIZE, scale=(0.8, 1.0)),
    transforms.RandomHorizontalFlip(p=0.5),
    transforms.RandomVerticalFlip(p=0.2),
    transforms.RandomRotation(degrees=15),
    transforms.ColorJitter(brightness=0.1, contrast=0.1, saturation=0.1),
    transforms.ToTensor(),
    transforms.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD)
])

val_transform = transforms.Compose([
    transforms.Resize((256, 256)),
    transforms.CenterCrop(IMAGE_SIZE),
    transforms.ToTensor(),
    transforms.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD)
])

full_dataset = datasets.ImageFolder(root=str(DATA_DIR), transform=train_transform)
classes = full_dataset.classes
class_to_idx = full_dataset.class_to_idx
idx_to_class = {v: k for k, v in class_to_idx.items()}

# Save classes.json
with open(OUTPUT_DIR / "classes.json", "w") as f:
    json.dump(classes, f, indent=2)

total_len = len(full_dataset)
val_len = int(total_len * 0.15)
test_len = int(total_len * 0.15)
train_len = total_len - val_len - test_len

train_subset, val_subset, test_subset = random_split(
    full_dataset, [train_len, val_len, test_len],
    generator=torch.Generator().manual_seed(42)
)

val_subset.dataset = datasets.ImageFolder(root=str(DATA_DIR), transform=val_transform)
test_subset.dataset = datasets.ImageFolder(root=str(DATA_DIR), transform=val_transform)

BATCH_SIZE = 64 if torch.cuda.is_available() else 32
train_loader = DataLoader(train_subset, batch_size=BATCH_SIZE, shuffle=True, num_workers=2, pin_memory=True)
val_loader = DataLoader(val_subset, batch_size=BATCH_SIZE, shuffle=False, num_workers=2, pin_memory=True)
test_loader = DataLoader(test_subset, batch_size=BATCH_SIZE, shuffle=False, num_workers=2, pin_memory=True)

print(f"📊 Dataset split: {train_len} Train | {val_len} Val | {test_len} Test images across {len(classes)} classes.")

# ------------------------------------------------------------------------------
# 4. MobileNetV3 Architecture Setup
# ------------------------------------------------------------------------------
print("🧠 Building MobileNetV3-Small with custom classifier head...")
model = mobilenet_v3_small(weights=MobileNet_V3_Small_Weights.DEFAULT)
in_features = model.classifier[0].in_features

model.classifier = nn.Sequential(
    nn.Linear(in_features, 256),
    nn.Hardswish(),
    nn.Dropout(p=0.2),
    nn.Linear(256, len(classes))
)
model = model.to(device)

criterion = nn.CrossEntropyLoss(label_smoothing=0.05)

def train_epoch(model, loader, optimizer):
    model.train()
    running_loss, correct, total = 0.0, 0, 0
    for imgs, lbls in loader:
        imgs, lbls = imgs.to(device), lbls.to(device)
        optimizer.zero_grad()
        outs = model(imgs)
        loss = criterion(outs, lbls)
        loss.backward()
        optimizer.step()
        running_loss += loss.item() * imgs.size(0)
        _, preds = outs.max(1)
        correct += preds.eq(lbls).sum().item()
        total += lbls.size(0)
    return running_loss / total, correct / total

def val_epoch(model, loader):
    model.eval()
    running_loss, correct, total = 0.0, 0, 0
    with torch.no_grad():
        for imgs, lbls in loader:
            imgs, lbls = imgs.to(device), lbls.to(device)
            outs = model(imgs)
            loss = criterion(outs, lbls)
            running_loss += loss.item() * imgs.size(0)
            _, preds = outs.max(1)
            correct += preds.eq(lbls).sum().item()
            total += lbls.size(0)
    return running_loss / total, correct / total

# ------------------------------------------------------------------------------
# 5. Phase 1: Feature Extractor Frozen (Head Only)
# ------------------------------------------------------------------------------
print("\n" + "="*50)
print("📌 PHASE 1: Training Classifier Head (Backbone Locked)")
print("="*50)

for param in model.features.parameters():
    param.requires_grad = False
for param in model.classifier.parameters():
    param.requires_grad = True

opt1 = torch.optim.AdamW(filter(lambda p: p.requires_grad, model.parameters()), lr=1e-3, weight_decay=1e-4)
best_acc = 0.0
BEST_MODEL_PATH = OUTPUT_DIR / "model.pth"

for epoch in range(1, 6):
    t0 = time.time()
    t_loss, t_acc = train_epoch(model, train_loader, opt1)
    v_loss, v_acc = val_epoch(model, val_loader)
    sec = time.time() - t0
    print(f"Epoch {epoch}/5 ({sec:.1f}s) | Train: {t_acc*100:.2f}%, Loss: {t_loss:.4f} | Val: {v_acc*100:.2f}%, Loss: {v_loss:.4f}")
    if v_acc > best_acc:
        best_acc = v_acc
        torch.save(model.state_dict(), BEST_MODEL_PATH)

# ------------------------------------------------------------------------------
# 6. Phase 2: Fine-Tuning Top Residual Blocks
# ------------------------------------------------------------------------------
print("\n" + "="*50)
print("📌 PHASE 2: Fine-Tuning Top Inverted Residual Layers")
print("="*50)

# Unfreeze top 2 residual blocks
for i, layer in enumerate(model.features):
    if i >= len(model.features) - 2:
        for p in layer.parameters():
            p.requires_grad = True

opt2 = torch.optim.AdamW(filter(lambda p: p.requires_grad, model.parameters()), lr=1e-4, weight_decay=1e-4)
sched2 = torch.optim.lr_scheduler.CosineAnnealingLR(opt2, T_max=10, eta_min=1e-6)

for epoch in range(1, 11):
    t0 = time.time()
    t_loss, t_acc = train_epoch(model, train_loader, opt2)
    v_loss, v_acc = val_epoch(model, val_loader)
    sched2.step()
    sec = time.time() - t0
    print(f"FineTune {epoch}/10 ({sec:.1f}s) | Train: {t_acc*100:.2f}%, Loss: {t_loss:.4f} | Val: {v_acc*100:.2f}%, Loss: {v_loss:.4f}")
    if v_acc > best_acc:
        best_acc = v_acc
        torch.save(model.state_dict(), BEST_MODEL_PATH)
        print(f"  ★ Best checkpoint updated: {best_acc*100:.2f}%")

print(f"\n🎉 Finished Training! Peak Validation Accuracy: {best_acc*100:.2f}%")

# ------------------------------------------------------------------------------
# 7. Evaluation & Confusion Matrix
# ------------------------------------------------------------------------------
print("\n" + "="*50)
print("📊 Generating Test Set Evaluation & Confusion Matrix")
print("="*50)

model.load_state_dict(torch.load(BEST_MODEL_PATH, map_location=device))
model.eval()

y_true, y_pred = [], []
with torch.no_grad():
    for imgs, lbls in test_loader:
        imgs = imgs.to(device)
        outs = model(imgs)
        _, preds = outs.max(1)
        y_true.extend(lbls.numpy())
        y_pred.extend(preds.cpu().numpy())

clean_names = [c.replace("Tomato___", "").replace("Tomato__", "").replace("Tomato_", "") for c in classes]
print("\n" + classification_report(y_true, y_pred, target_names=clean_names))

with open(OUTPUT_DIR / "classification_report.json", "w") as f:
    json.dump(classification_report(y_true, y_pred, target_names=clean_names, output_dict=True), f, indent=2)

cm = confusion_matrix(y_true, y_pred)
plt.figure(figsize=(10, 8))
sns.heatmap(cm, annot=True, fmt="d", cmap="Greens", xticklabels=clean_names, yticklabels=clean_names)
plt.title("CropTriage: Test Set Confusion Matrix")
plt.xlabel("Predicted Disease")
plt.ylabel("Actual Disease")
plt.xticks(rotation=45, ha="right")
plt.tight_layout()
plt.savefig(OUTPUT_DIR / "confusion_matrix.png", dpi=300)
plt.close()
print("📈 Saved confusion_matrix.png!")

# ------------------------------------------------------------------------------
# 8. Export TorchScript Model (.pt)
# ------------------------------------------------------------------------------
print("\n" + "="*50)
print("📦 Compiling TorchScript Model for FastAPI Production")
print("="*50)
model_cpu = model.to("cpu")
model_cpu.eval()
example_tensor = torch.randn(1, 3, *IMAGE_SIZE)
traced_model = torch.jit.trace(model_cpu, example_tensor)
SCRIPTED_PATH = OUTPUT_DIR / "model_scripted.pt"
traced_model.save(str(SCRIPTED_PATH))
print(f"✅ Exported: {SCRIPTED_PATH}")

# ------------------------------------------------------------------------------
# 9. Package Everything into Zip
# ------------------------------------------------------------------------------
ZIP_PATH = Path("/kaggle/working/CropTriage_Weights.zip") if Path("/kaggle/working").exists() else Path("./CropTriage_Weights.zip")
with zipfile.ZipFile(ZIP_PATH, 'w', zipfile.ZIP_DEFLATED) as zipf:
    zipf.write(BEST_MODEL_PATH, arcname="model.pth")
    zipf.write(SCRIPTED_PATH, arcname="model_scripted.pt")
    zipf.write(OUTPUT_DIR / "classes.json", arcname="classes.json")
    zipf.write(OUTPUT_DIR / "confusion_matrix.png", arcname="confusion_matrix.png")
    zipf.write(OUTPUT_DIR / "classification_report.json", arcname="classification_report.json")

print("\n" + "*"*60)
print(f"🏆 ALL ARTIFACTS PACKAGED TO: {ZIP_PATH}")
print("You can download this zip file directly from Kaggle's Output panel!")
print("*"*60)
