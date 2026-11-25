"""
Evaluation module: calculates accuracy, precision, recall, F1, and confusion matrix heatmap.
"""
import argparse
import json
from pathlib import Path
import torch
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.metrics import classification_report, confusion_matrix

from ml import config
from ml.model import create_mobilenet_v3
from ml.dataset import create_dataloaders


def evaluate(data_dir: str, weights_path: str = str(config.MODEL_SAVE_PATH), device: str = "cpu"):
    dev = torch.device(device)
    print(f"Evaluating model on: {dev}")

    # Load dataloaders
    _, _, test_loader, idx_to_class = create_dataloaders(data_dir=data_dir)
    class_names = [idx_to_class[i] for i in range(len(idx_to_class))]

    # Load model
    model = create_mobilenet_v3(num_classes=len(class_names), pretrained=False)
    model.load_state_dict(torch.load(weights_path, map_location=dev))
    model.to(dev)
    model.eval()

    y_true = []
    y_pred = []

    with torch.no_grad():
        for images, labels in test_loader:
            images = images.to(dev)
            outputs = model(images)
            _, preds = outputs.max(1)
            y_true.extend(labels.cpu().numpy())
            y_pred.extend(preds.cpu().numpy())

    y_true = np.array(y_true)
    y_pred = np.array(y_pred)

    # Classification report
    report = classification_report(y_true, y_pred, target_names=class_names, output_dict=True)
    print("\n--- Classification Report ---")
    print(classification_report(y_true, y_pred, target_names=class_names))

    report_path = config.WEIGHTS_DIR / "classification_report.json"
    with open(report_path, "w") as f:
        json.dump(report, f, indent=2)
    print(f"Saved metrics report to: {report_path}")

    # Confusion matrix
    cm = confusion_matrix(y_true, y_pred)
    plt.figure(figsize=(10, 8))
    sns.heatmap(
        cm, annot=True, fmt="d", cmap="Greens",
        xticklabels=[c.replace("Tomato___", "") for c in class_names],
        yticklabels=[c.replace("Tomato___", "") for c in class_names]
    )
    plt.title("CropTriage: Confusion Matrix on Test Set")
    plt.xlabel("Predicted Class")
    plt.ylabel("Ground Truth Class")
    plt.xticks(rotation=45, ha="right")
    plt.tight_layout()

    cm_path = config.WEIGHTS_DIR / "confusion_matrix.png"
    plt.savefig(cm_path, dpi=300)
    plt.close()
    print(f"Saved confusion matrix plot to: {cm_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=str, required=True)
    parser.add_argument("--weights", type=str, default=str(config.MODEL_SAVE_PATH))
    parser.add_argument("--device", type=str, default="cuda" if torch.cuda.is_available() else "cpu")
    args = parser.parse_args()

    evaluate(args.data_dir, args.weights, args.device)
