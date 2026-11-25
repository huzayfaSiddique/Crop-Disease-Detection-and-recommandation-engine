"""
MobileNetV3 Model Architecture for Crop Disease Classification.
"""
import torch
import torch.nn as nn
from torchvision.models import mobilenet_v3_small, MobileNet_V3_Small_Weights


def create_mobilenet_v3(num_classes: int = 10, pretrained: bool = True) -> nn.Module:
    """
    Instantiates MobileNetV3-Small with custom classification head for plant disease triage.
    """
    weights = MobileNet_V3_Small_Weights.DEFAULT if pretrained else None
    model = mobilenet_v3_small(weights=weights)

    # In MobileNetV3-Small, the first linear layer in classifier has in_features=576
    in_features = model.classifier[0].in_features

    # Replace classifier with custom 2-layer MLP with dropout
    model.classifier = nn.Sequential(
        nn.Linear(in_features, 256),
        nn.Hardswish(),
        nn.Dropout(p=0.2),
        nn.Linear(256, num_classes)
    )

    return model


def freeze_backbone(model: nn.Module) -> None:
    """
    Freezes all backbone feature extractor layers (Phase 1 head training).
    """
    for param in model.features.parameters():
        param.requires_grad = False

    # Ensure classifier head is trainable
    for param in model.classifier.parameters():
        param.requires_grad = True


def unfreeze_top_layers(model: nn.Module, num_blocks: int = 2) -> None:
    """
    Unfreezes the top N inverted residual blocks of MobileNetV3 for Phase 2 fine-tuning.
    """
    # Total blocks in MobileNetV3-Small features is 12 (indices 0 to 11)
    total_layers = len(model.features)
    unfreeze_from = max(0, total_layers - num_blocks)

    for i, layer in enumerate(model.features):
        requires_grad = i >= unfreeze_from
        for param in layer.parameters():
            param.requires_grad = requires_grad

    # Classifier head remains trainable
    for param in model.classifier.parameters():
        param.requires_grad = True
