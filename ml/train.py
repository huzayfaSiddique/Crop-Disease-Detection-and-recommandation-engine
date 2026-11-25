"""
Staged 2-phase Transfer Learning training script.
"""
import argparse
import json
import time
from pathlib import Path
import torch
import torch.nn as nn
from torch.optim import AdamW
from torch.optim.lr_scheduler import CosineAnnealingLR
from tqdm import tqdm

from ml import config
from ml.model import create_mobilenet_v3, freeze_backbone, unfreeze_top_layers
from ml.dataset import create_dataloaders


def train_one_epoch(model, loader, criterion, optimizer, device):
    model.train()
    running_loss = 0.0
    correct = 0
    total = 0

    for images, labels in tqdm(loader, desc="Training Batch", leave=False):
        images, labels = images.to(device), labels.to(device)

        optimizer.zero_grad()
        outputs = model(images)
        loss = criterion(outputs, labels)
        loss.backward()
        optimizer.step()

        running_loss += loss.item() * images.size(0)
        _, preds = outputs.max(1)
        correct += preds.eq(labels).sum().item()
        total += labels.size(0)

    epoch_loss = running_loss / total
    epoch_acc = correct / total
    return epoch_loss, epoch_acc


def validate(model, loader, criterion, device):
    model.eval()
    running_loss = 0.0
    correct = 0
    total = 0

    with torch.no_grad():
        for images, labels in tqdm(loader, desc="Validating", leave=False):
            images, labels = images.to(device), labels.to(device)
            outputs = model(images)
            loss = criterion(outputs, labels)

            running_loss += loss.item() * images.size(0)
            _, preds = outputs.max(1)
            correct += preds.eq(labels).sum().item()
            total += labels.size(0)

    val_loss = running_loss / total
    val_acc = correct / total
    return val_loss, val_acc


def main():
    parser = argparse.ArgumentParser(description="CropTriage Transfer Learning Training")
    parser.add_argument("--data-dir", type=str, required=True, help="Path to PlantVillage tomato classes")
    parser.add_argument("--epochs1", type=int, default=config.PHASE1_EPOCHS, help="Phase 1 head epochs")
    parser.add_argument("--epochs2", type=int, default=config.PHASE2_EPOCHS, help="Phase 2 fine-tune epochs")
    parser.add_argument("--batch-size", type=int, default=config.BATCH_SIZE, help="Training batch size")
    parser.add_argument("--device", type=str, default="cuda" if torch.cuda.is_available() else "cpu", help="Device (cpu/cuda)")
    args = parser.parse_args()

    device = torch.device(args.device)
    print(f"🚀 Initializing training on: {device}")

    # Prepare loaders
    train_loader, val_loader, test_loader, idx_to_class = create_dataloaders(
        data_dir=args.data_dir,
        batch_size=args.batch_size
    )
    print(f"Dataset loaded: {len(idx_to_class)} classes identified.")

    # Save classes map
    config.WEIGHTS_DIR.mkdir(parents=True, exist_ok=True)
    with open(config.CLASSES_PATH, "w") as f:
        json.dump(list(idx_to_class.values()), f, indent=2)

    # Initialize model
    model = create_mobilenet_v3(num_classes=len(idx_to_class), pretrained=True).to(device)
    criterion = nn.CrossEntropyLoss(label_smoothing=config.LABEL_SMOOTHING)

    best_acc = 0.0
    history = {"train_loss": [], "train_acc": [], "val_loss": [], "val_acc": []}

    # ----------------------------------------------------
    # Phase 1: Feature Extraction (Backbone Frozen)
    # ----------------------------------------------------
    print("\n--- Starting Phase 1: Classifier Head Training ---")
    freeze_backbone(model)
    optimizer1 = AdamW(filter(lambda p: p.requires_grad, model.parameters()), lr=config.PHASE1_LR, weight_decay=config.WEIGHT_DECAY)

    for epoch in range(1, args.epochs1 + 1):
        t0 = time.time()
        train_loss, train_acc = train_one_epoch(model, train_loader, criterion, optimizer1, device)
        val_loss, val_acc = validate(model, val_loader, criterion, device)
        elapsed = time.time() - t0

        print(f"Epoch [{epoch}/{args.epochs1}] ({elapsed:.1f}s) - Train Loss: {train_loss:.4f}, Acc: {train_acc*100:.2f}% | Val Loss: {val_loss:.4f}, Acc: {val_acc*100:.2f}%")
        history["train_loss"].append(train_loss)
        history["train_acc"].append(train_acc)
        history["val_loss"].append(val_loss)
        history["val_acc"].append(val_acc)

        if val_acc > best_acc:
            best_acc = val_acc
            torch.save(model.state_dict(), config.MODEL_SAVE_PATH)
            print(f"  ★ New best model checkpoint saved: {best_acc*100:.2f}%")

    # ----------------------------------------------------
    # Phase 2: Fine-Tuning (Top Inverted Residual Blocks Unfrozen)
    # ----------------------------------------------------
    print("\n--- Starting Phase 2: Deep Fine-Tuning ---")
    unfreeze_top_layers(model, num_blocks=2)
    optimizer2 = AdamW(filter(lambda p: p.requires_grad, model.parameters()), lr=config.PHASE2_LR, weight_decay=config.WEIGHT_DECAY)
    scheduler2 = CosineAnnealingLR(optimizer2, T_max=args.epochs2, eta_min=1e-6)

    for epoch in range(1, args.epochs2 + 1):
        t0 = time.time()
        train_loss, train_acc = train_one_epoch(model, train_loader, criterion, optimizer2, device)
        val_loss, val_acc = validate(model, val_loader, criterion, device)
        scheduler2.step()
        elapsed = time.time() - t0

        print(f"FineTune [{epoch}/{args.epochs2}] ({elapsed:.1f}s) - Train Loss: {train_loss:.4f}, Acc: {train_acc*100:.2f}% | Val Loss: {val_loss:.4f}, Acc: {val_acc*100:.2f}%")
        history["train_loss"].append(train_loss)
        history["train_acc"].append(train_acc)
        history["val_loss"].append(val_loss)
        history["val_acc"].append(val_acc)

        if val_acc > best_acc:
            best_acc = val_acc
            torch.save(model.state_dict(), config.MODEL_SAVE_PATH)
            print(f"  ★ New best model checkpoint saved: {best_acc*100:.2f}%")

    print(f"\n✅ Training completed! Peak validation accuracy: {best_acc*100:.2f}%")
    print(f"Saved weights to: {config.MODEL_SAVE_PATH}")


if __name__ == "__main__":
    main()
