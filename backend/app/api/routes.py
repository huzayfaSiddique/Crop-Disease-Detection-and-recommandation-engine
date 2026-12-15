import time

from fastapi import APIRouter, File, HTTPException, Request, UploadFile
from starlette.concurrency import run_in_threadpool

from backend.app import config
from backend.app.api.schemas import AnalysisView, CropName, DiseaseDetails, DiseaseListItem, HealthResponse, PredictionResponse
from backend.app.services.triage_service import build_calibrated_response, details
from backend.app.utils.image_utils import process_and_validate_image

router = APIRouter()


def ready(request: Request):
    service = request.app.state.model
    if service.model is None:
        raise HTTPException(503, "The five-crop model is unavailable. Check the v2 bundle and restart.")
    return service


@router.post("/predict", response_model=PredictionResponse)
async def predict_crop_disease(
    request: Request,
    file: UploadFile = File(...),
    crop: CropName | None = None,
    view: AnalysisView = "full",
):
    service = ready(request)
    if view == "center" and crop is None:
        raise HTTPException(422, "Choose the crop before analyzing the center of a photo.")
    if len((await request.form()).multi_items()) != 1:
        raise HTTPException(422, "Send exactly one image in the file field.")
    image = await run_in_threadpool(process_and_validate_image, file)
    result = await run_in_threadpool(service.predict, image, focus=view == "center")
    return build_calibrated_response(result, service.profiles, expected_crop=crop, view=view)


@router.get("/health", response_model=HealthResponse)
async def health_check(request: Request):
    service = request.app.state.model
    loaded = service.model is not None
    return HealthResponse(
        status="ONLINE" if loaded else "UNAVAILABLE",
        uptime_seconds=round(time.monotonic() - service.started, 2),
        device="CPU", model_loaded=loaded,
        model_path=f"{config.MODEL_DIR.name}/model_scripted.pt",
        num_classes=len(service.classes), supported_classes=service.classes,
    )


@router.get("/diseases", response_model=list[DiseaseListItem])
async def list_supported_diseases(request: Request):
    service = ready(request)
    return [
        DiseaseListItem(class_name=name, **details(name, service.profiles).model_dump())
        for name in service.classes
        if not name.startswith("Out_of_Scope___") and not name.endswith("___Healthy")
    ]


@router.get("/diseases/{class_name}", response_model=DiseaseDetails)
async def get_disease_details(request: Request, class_name: str):
    service = ready(request)
    if class_name not in service.profiles:
        raise HTTPException(404, "No educational profile is available for this condition.")
    return details(class_name, service.profiles)
