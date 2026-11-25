"""
Dataset loaders and preprocessing transforms for PlantVillage.
"""
from pathlib import Path
from typing import Tuple, Dict
import torch
from torch.utils.data import DataLoader, random_split
from torchvision import datasets, transforms
from ml import config


def get_train_transforms() -> transforms.Compose:
    """
    Data augmentation transforms for training.
    """
    return transforms.Compose([
        transforms.Resize((256, 256)),
        transforms.RandomResizedCrop(config.IMAGE_SIZE, scale=(0.8, 1.0)),
        transforms.RandomHorizontalFlip(p=0.5),
        transforms.RandomVerticalFlip(p=0.2),
        transforms.RandomRotation(degrees=15),
        transforms.ColorJitter(brightness=0.1, contrast=0.1, saturation=0.1),
        transforms.ToTensor(),
        transforms.Normalize(mean=config.IMAGENET_MEAN, std=config.IMAGENET_STD)
    ])


def get_val_transforms() -> transforms.Compose:
    """
    Deterministic evaluation transforms for validation and testing.
    """
    return transforms.Compose([
        transforms.Resize((256, 256)),
        transforms.CenterCrop(config.IMAGE_SIZE),
        transforms.ToTensor(),
        transforms.Normalize(mean=config.IMAGENET_MEAN, std=config.IMAGENET_STD)
    ])


def create_dataloaders(
    data_dir: str or Path,
    batch_size: int = config.BATCH_SIZE,
    val_split: float = 0.15,
    test_split: float = 0.15,
    num_workers: int = config.NUM_WORKERS
) -> Tuple[DataLoader, DataLoader, DataLoader, Dict[int, str]]:
    """
    Creates stratified train, validation, and test dataloaders from an ImageFolder structure.
    """
    data_path = Path(data_dir)
    if not data_path.exists():
        raise FileNotFoundError(f"Data directory does not exist: {data_path}")

    # Temporary dataset to extract total length and class mapping
    full_dataset = datasets.ImageFolder(root=str(data_path), transform=get_train_transforms())
    classes = full_dataset.classes
    class_to_idx = full_dataset.class_to_idx

    total_len = len(full_dataset)
    test_len = int(total_len * test_split)
    val_len = int(total_len * val_split)
    train_len = total_len - val_len - test_len

    train_subset, val_subset, test_subset = random_split(
        full_dataset,
        [train_len, val_len, test_len],
        generator=torch.Generator().manual_seed(42)
    )

    # Apply validation transforms to val and test subsets
    val_dataset = datasets.ImageFolder(root=str(data_path), transform=get_val_transforms())
    test_dataset = datasets.ImageFolder(root=str(data_path), transform=get_val_transforms())

    val_subset.dataset = val_dataset
    test_subset.dataset = test_dataset

    train_loader = DataLoader(
        train_subset, batch_size=batch_size, shuffle=True,
        num_workers=num_workers, pin_memory=True
    )
    val_loader = DataLoader(
        val_subset, batch_size=batch_size, shuffle=False,
        num_workers=num_workers, pin_memory=True
    )
    test_loader = DataLoader(
        test_subset, batch_size=batch_size, shuffle=False,
        num_workers=num_workers, pin_memory=True
    )

    idx_to_class = {idx: cls_name for cls_name, idx in class_to_idx.items()}
    return train_loader, val_loader, test_loader, idx_to_class
