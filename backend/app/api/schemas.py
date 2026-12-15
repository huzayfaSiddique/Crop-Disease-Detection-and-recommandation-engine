"""
Pydantic schemas for request and response validation.
"""
from typing import List, Literal, Optional
from pydantic import BaseModel, Field

CropName = Literal["Chilli", "Citrus", "Potato", "Tomato", "Wheat"]
AnalysisView = Literal["full", "center"]
DecisionReason = Literal["out_of_scope", "low_confidence", "crop_mismatch", "views_disagree"]


class TopPrediction(BaseModel):
    class_name: str = Field(..., description="Technical model class identifier")
    display_name: str = Field(..., description="Human-readable common disease name")
    confidence: float = Field(..., description="Probability score between 0.0 and 1.0")
    confidence_pct: str = Field(..., description="Formatted percentage string (e.g. '94.2%')")


class DiseaseDetails(BaseModel):
    display_name: str
    crop: str
    pathogen: str
    urgency: str
    symptoms: List[str]
    organic_remedies: List[str]
    chemical_remedies: List[str]
    prevention: List[str]


class PredictionResponse(BaseModel):
    success: bool
    filename: str
    latency_ms: float
    triage_level: str = Field(..., description="'HIGH', 'MODERATE', or 'UNCERTAIN'")
    status_color: str = Field(..., description="'EMERALD_GREEN', 'AMBER_YELLOW', or 'ROSE_RED'")
    confidence: float
    confidence_pct: str
    predicted_class: str
    display_name: str
    top3_predictions: List[TopPrediction]
    action_guidance: str
    details: DiseaseDetails
    retake_guidelines: Optional[List[str]] = None
    decision_reason: Optional[DecisionReason] = None
    analysis_view: AnalysisView = "full"


class HealthResponse(BaseModel):
    status: str
    uptime_seconds: float
    device: str
    model_loaded: bool
    model_path: str
    num_classes: int
    supported_classes: List[str]


class DiseaseListItem(BaseModel):
    class_name: str
    display_name: str
    crop: str
    pathogen: str
    urgency: str
