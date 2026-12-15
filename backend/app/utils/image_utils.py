"""
Multi-layer secure image validation and preprocessing utility.
Protects against double-extension attacks (shell.php.jpg), fake headers, and corrupted files.
"""
import io
from PIL import Image
from fastapi import HTTPException, status, UploadFile

from backend.app import config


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


def process_and_validate_image(file: UploadFile) -> io.BytesIO:
    """Validate the upload without transforming or re-encoding it."""
    # 1. Filename checks
    validate_filename_security(file.filename or "")

    # 2. Read in-memory bytes
    contents = file.file.read(config.MAX_FILE_SIZE_BYTES + 1)
    if len(contents) > config.MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds maximum allowed size of {config.MAX_FILE_SIZE_BYTES // (1024 * 1024)} MiB."
        )

    if len(contents) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty (0 bytes)."
        )

    # 3. Magic byte signature check
    fmt = validate_magic_bytes(contents[:16])
    extension = file.filename.lower().rsplit(".", 1)[-1]
    if extension == "jpg":
        extension = "jpeg"
    if file.content_type != f"image/{fmt.lower()}" or extension != fmt.lower():
        raise HTTPException(415, "Image type does not match the uploaded file.")

    # 4. Deep Pillow decoding
    try:
        with Image.open(io.BytesIO(contents), formats=[fmt]) as image:
            # The reference pads to a square before resizing.
            if max(image.size) > 8192:
                raise HTTPException(413, "Choose a photo up to 8192 pixels per side.")
            image.verify()
        with Image.open(io.BytesIO(contents)) as image:
            image.load()
            # Match the model's RGB input. Some transparent artwork retains
            # detail only in alpha, which the reference model does not use.
            if all(low == high for low, high in image.convert("RGB").getextrema()):
                raise HTTPException(422, detail={
                    "code": "flat_image",
                    "message": "The photo has no visible detail for analysis. Choose a clear leaf photo.",
                })
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
        raise HTTPException(400, "Cannot decode the photo. Choose another image.") from exc
    stream = io.BytesIO(contents)
    stream.name = file.filename
    return stream
