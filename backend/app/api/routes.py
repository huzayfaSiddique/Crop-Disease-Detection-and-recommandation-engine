"""
FastAPI REST routes for CropTriage.
"""
import time
from typing import List
from fastapi import APIRouter, UploadFile, File, HTTPException, status

from backend.app.api.schemas import (
    PredictionResponse,
    HealthResponse,
    DiseaseListItem,
    DiseaseDetails
)
from backend.app.services.model_service import ModelService
from backend.app.services.triage_service import build_calibrated_response
from backend.app.utils.image_utils import process_and_validate_image

router = APIRouter()


@router.post(
    "/predict",
    response_model=PredictionResponse,
    summary="Upload and diagnose plant leaf image",
    description="Accepts an uploaded leaf photo, verifies security, runs MobileNetV3 inference, and outputs calibrated HCI decision guidance."
)
async def predict_crop_disease(file: UploadFile = File(...)):
    # 1. Multi-layer security validation & in-memory preprocessing
    tensor, sanitized_filename = await process_and_validate_image(file)

    # 2. Fast TorchScript inference
    model_service = ModelService.get_instance()
    latency_ms, predictions = model_service.predict(tensor, top_k=3)

    # 3. Apply HCI confidence calibration & link agronomic knowledge
    response = build_calibrated_response(
        filename=sanitized_filename,
        latency_ms=latency_ms,
        predictions=predictions,
        disease_info=model_service.disease_info
    )

    return response


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="System and Model Health Check"
)
async def health_check():
    model_service = ModelService.get_instance()
    uptime = time.time() - model_service.start_time

    return HealthResponse(
        status="ONLINE",
        uptime_seconds=round(uptime, 2),
        device=str(model_service.device).upper(),
        model_loaded=model_service.is_loaded,
        model_path=model_service.model_name,
        num_classes=len(model_service.classes),
        supported_classes=model_service.classes
    )


@router.get(
    "/diseases",
    response_model=List[DiseaseListItem],
    summary="List all supported plant disease profiles"
)
async def list_supported_diseases():
    model_service = ModelService.get_instance()
    items = []
    for c_name in model_service.classes:
        info = model_service.disease_info.get(c_name, {})
        items.append(DiseaseListItem(
            class_name=c_name,
            display_name=info.get("display_name", c_name),
            crop=info.get("crop", "Tomato"),
            pathogen=info.get("pathogen", "Unknown"),
            urgency=info.get("urgency", "Medium")
        ))
    return items


@router.get(
    "/diseases/{class_name}",
    response_model=DiseaseDetails,
    summary="Get full biological profile and remedies for a specific disease"
)
async def get_disease_details(class_name: str):
    model_service = ModelService.get_instance()
    if class_name not in model_service.disease_info:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Disease '{class_name}' not found in knowledge base."
        )

    info = model_service.disease_info[class_name]
    return DiseaseDetails(
        display_name=info.get("display_name", class_name),
        crop=info.get("crop", "Tomato"),
        pathogen=info.get("pathogen", "Unknown"),
        urgency=info.get("urgency", "Medium"),
        symptoms=list(info.get("symptoms", [])),
        organic_remedies=list(info.get("organic_remedies", [])),
        chemical_remedies=list(info.get("chemical_remedies", [])),
        prevention=list(info.get("prevention", []))
    )
