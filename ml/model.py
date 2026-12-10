"""
Model Architecture Factory and Inference Loader for CropTriage.
Supports MobileNetV3 (Small/Large), EfficientNetV2-S, ConvNeXt-Tiny,
Temperature Scaling calibration, and architecture-agnostic TorchScript loading.
"""
from pathlib import Path
from typing import Optional
import torch
import torch.nn as nn
from torchvision.models import (
    mobilenet_v3_small,
    MobileNet_V3_Small_Weights,
    mobilenet_v3_large,
    MobileNet_V3_Large_Weights,
    efficientnet_v2_s,
    EfficientNet_V2_S_Weights,
    convnext_tiny,
    ConvNeXt_Tiny_Weights,
)


class TempScaledModel(nn.Module):
    """Wraps a classification backbone with a calibrated Temperature Scaling parameter."""

    def __init__(self, backbone: nn.Module, temperature: float = 1.0):
        super().__init__()
        self.backbone = backbone
        self.temperature = nn.Parameter(torch.ones(1) * float(temperature))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.backbone(x) / self.temperature.clamp(min=0.05)


def build_backbone(
    architecture: str = "mobilenet_v3_large",
    num_classes: int = 10,
    pretrained: bool = True,
) -> nn.Module:
    """Instantiates any supported vision backbone with a regularized classification head."""
    if architecture == "mobilenet_v3_large":
        weights = MobileNet_V3_Large_Weights.DEFAULT if pretrained else None
        model = mobilenet_v3_large(weights=weights)
        in_features = model.classifier[0].in_features
        model.classifier = nn.Sequential(
            nn.Linear(in_features, 512),
            nn.Hardswish(),
            nn.Dropout(p=0.3),
            nn.Linear(512, num_classes),
        )
        return model

    if architecture == "mobilenet_v3_small":
        weights = MobileNet_V3_Small_Weights.DEFAULT if pretrained else None
        model = mobilenet_v3_small(weights=weights)
        in_features = model.classifier[0].in_features
        model.classifier = nn.Sequential(
            nn.Linear(in_features, 256),
            nn.Hardswish(),
            nn.Dropout(p=0.2),
            nn.Linear(256, num_classes),
        )
        return model

    if architecture == "efficientnet_v2_s":
        weights = EfficientNet_V2_S_Weights.DEFAULT if pretrained else None
        model = efficientnet_v2_s(weights=weights)
        in_features = model.classifier[1].in_features
        model.classifier = nn.Sequential(
            nn.Dropout(p=0.3),
            nn.Linear(in_features, 512),
            nn.SiLU(),
            nn.Dropout(p=0.2),
            nn.Linear(512, num_classes),
        )
        return model

    if architecture == "convnext_tiny":
        weights = ConvNeXt_Tiny_Weights.DEFAULT if pretrained else None
        model = convnext_tiny(weights=weights)
        in_features = model.classifier[2].in_features
        model.classifier[2] = nn.Sequential(
            nn.Dropout(p=0.3),
            nn.Linear(in_features, num_classes),
        )
        return model

    raise ValueError(f"Unsupported architecture: {architecture}")


def create_mobilenet_v3(
    num_classes: int = 10,
    pretrained: bool = True,
    variant: str = "large",
) -> nn.Module:
    """Backward-compatible wrapper for MobileNetV3 instantiation."""
    arch = f"mobilenet_v3_{variant}" if variant in ("small", "large") else variant
    return build_backbone(architecture=arch, num_classes=num_classes, pretrained=pretrained)


def freeze_backbone(model: nn.Module) -> None:
    """Freezes all backbone feature extractor layers (Phase 1 head training)."""
    for param in model.features.parameters():
        param.requires_grad = False
    for param in model.classifier.parameters():
        param.requires_grad = True


def unfreeze_top_layers(model: nn.Module, num_blocks: Optional[int] = None) -> None:
    """Unfreezes the top N feature blocks (or all blocks if num_blocks is None)."""
    total_layers = len(model.features)
    unfreeze_from = 0 if num_blocks is None else max(0, total_layers - num_blocks)

    for i, layer in enumerate(model.features):
        requires_grad = i >= unfreeze_from
        for param in layer.parameters():
            param.requires_grad = requires_grad

    for param in model.classifier.parameters():
        param.requires_grad = True


def load_inference_model(
    num_classes: int,
    scripted_path: Optional[Path] = None,
    weights_path: Optional[Path] = None,
    device: str = "cpu",
) -> nn.Module:
    """
    Loads the compiled TorchScript model if present (architecture-agnostic),
    otherwise auto-detects architecture/temperature from checkpoint state_dict.
    """
    if scripted_path is not None and scripted_path.exists():
        model = torch.jit.load(str(scripted_path), map_location=device)
        model.eval()
        return model

    if weights_path is not None and weights_path.exists():
        ckpt = torch.load(weights_path, map_location=device)
        if isinstance(ckpt, dict) and "state_dict" in ckpt and "architecture" in ckpt:
            arch = ckpt["architecture"]
            temp = ckpt.get("temperature", 1.0)
            backbone = build_backbone(architecture=arch, num_classes=num_classes, pretrained=False)
            backbone.load_state_dict(ckpt["state_dict"])
            model = TempScaledModel(backbone, temperature=temp)
        else:
            in_features = ckpt["classifier.0.weight"].shape[1]
            arch = "mobilenet_v3_large" if in_features == 960 else "mobilenet_v3_small"
            model = build_backbone(architecture=arch, num_classes=num_classes, pretrained=False)
            model.load_state_dict(ckpt)
        model.eval()
        return model

    raise FileNotFoundError("No compiled TorchScript model or state_dict weights found.")
