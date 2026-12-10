"""
Multi-layer secure image validation and preprocessing utility.
Protects against double-extension attacks (shell.php.jpg), fake headers, and corrupted files.
"""
import io
from pathlib import Path
from typing import Tuple
from PIL import Image
import torch
from torchvision import transforms
from fastapi import HTTPException, status, UploadFile

from backend.app import config


# In-memory preprocessing transforms matching PyTorch ImageNet standards
TRANSFORM = transforms.Compose([
    transforms.Resize((256, 256)),
    transforms.CenterCrop(config.IMAGE_SIZE),
    transforms.ToTensor(),
    transforms.Normalize(mean=config.IMAGENET_MEAN, std=config.IMAGENET_STD)
])


def validate_filename_security(filename: str) -> None:
    """
    Guards against multi-extension attacks (e.g. shell.php.jpg, exploit.sh.png).
    """
    if not filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file must have a valid filename."
        )

    parts = filename.lower().split(".")
    if len(parts) < 2:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File has no extension. Please upload a valid image (.jpg, .png, .webp)."
        )

    # 1. Check final extension
    final_ext = f".{parts[-1]}"
    if final_ext not in config.ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file extension '{final_ext}'. Allowed formats: {', '.join(config.ALLOWED_EXTENSIONS)}"
        )

    # 2. Check inner extensions for executable/script tokens (e.g., shell.php.jpg)
    for inner_part in parts[:-1]:
        if inner_part in config.FORBIDDEN_SCRIPT_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Security violation: Dangerous multi-extension detected in '{filename}'. Disguised script '{inner_part}' is strictly blocked."
            )


def validate_magic_bytes(header: bytes) -> str:
    """
    Verifies the file's raw initial byte signature to ensure it is a genuine image.
    """
    if len(header) < 12:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File is too short or empty to be a valid image."
        )

    # JPEG: starts with FF D8 FF
    if header.startswith(b"\xff\xd8\xff"):
        return "JPEG"

    # PNG: starts with 89 50 4E 47 0D 0A 1A 0A
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return "PNG"

    # WEBP: starts with RIFF....WEBP
    if header.startswith(b"RIFF") and header[8:12] == b"WEBP":
        return "WEBP"

    # If it starts with script tokens like #!/bin or <?php or <!DOCTYPE
    if header.startswith(b"#!") or header.startswith(b"<?php") or header.startswith(b"<!DOC"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Security violation: File begins with script/code signature. Disguised executable files are blocked."
        )

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Invalid image signature. File header does not match valid JPEG, PNG, or WEBP image."
    )


async def process_and_validate_image(file: UploadFile) -> Tuple[torch.Tensor, str]:
    """
    Complete defensive validation pipeline:
    1. Checks filename security (double extension defense).
    2. Reads in-memory bytes and checks max size limit.
    3. Validates raw magic byte signatures.
    4. Executes deep Pillow raster decode (detects polyglots & corrupted files).
    5. Returns PyTorch input tensor [1, 3, 224, 224].
    """
    # 1. Filename checks
    validate_filename_security(file.filename or "")

    # 2. Read in-memory bytes
    contents = await file.read()
    if len(contents) > config.MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {config.MAX_FILE_SIZE_BYTES / (1024 * 1024):.0f} MB."
        )

    if len(contents) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty (0 bytes)."
        )

    # 3. Magic byte signature check
    validate_magic_bytes(contents[:16])

    # 4. Deep Pillow decoding
    try:
        # First verify container integrity
        img_verify = Image.open(io.BytesIO(contents))
        img_verify.verify()

        # Re-open and convert to RGB pixels
        img = Image.open(io.BytesIO(contents)).convert("RGB")
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Corrupted or invalid image container: Unable to decode pixel raster ({str(e)})."
        )

    # 5. Transform into PyTorch tensor
    tensor = TRANSFORM(img).unsqueeze(0)
    return tensor, file.filename or "unknown.jpg"
