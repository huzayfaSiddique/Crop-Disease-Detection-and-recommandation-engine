"""
HCI Confidence Calibration & Agronomic Decision Support Service.
Enforces the 3-tier safety state machine and strips remedies on uncertain images.
"""
from typing import List, Tuple, Dict, Any
from backend.app import config
from backend.app.api.schemas import PredictionResponse, TopPrediction, DiseaseDetails


RETAKE_TIPS = [
    "Ensure the photograph is focused directly on a single leaf blade.",
    "Take the photo in bright, natural, indirect daylight to avoid harsh shadows or flash glare.",
    "Hold the camera 6 to 10 inches away and tap the screen to lock focus on the spots.",
    "Ensure the background is clean (avoid overlapping weeds or distant soil).",
    "To protect your crops from chemical damage, do not apply pesticides based on an uncertain reading."
]


def build_calibrated_response(
    filename: str,
    latency_ms: float,
    predictions: List[Tuple[str, float]],
    disease_info: Dict[str, Any]
) -> PredictionResponse:
    """
    Applies HCI confidence calibration to raw AI predictions.
    """
    top1_class, top1_conf = predictions[0]

    # Map top 3 predictions to schema
    top3_list: List[TopPrediction] = []
    for c_name, conf_val in predictions[:3]:
        info = disease_info.get(c_name, {})
        d_name = info.get("display_name", c_name)
        top3_list.append(TopPrediction(
            class_name=c_name,
            display_name=d_name,
            confidence=round(conf_val, 4),
            confidence_pct=f"{conf_val * 100:.1f}%"
        ))

    primary_info = disease_info.get(top1_class, {})
    primary_display_name = primary_info.get("display_name", top1_class)

    # 3-Tier HCI State Machine
    if top1_conf >= config.HIGH_CONFIDENCE_THRESHOLD:
        triage_level = "HIGH"
        status_color = "EMERALD_GREEN"
        action_guidance = "Definitive diagnosis. Model confidence is high (>=85%). Safe for immediate agronomic treatment."
        chemical_remedies = list(primary_info.get("chemical_remedies", []))
        retake_guidelines = None

    elif top1_conf >= config.MODERATE_CONFIDENCE_THRESHOLD:
        triage_level = "MODERATE"
        status_color = "AMBER_YELLOW"
        action_guidance = "Probable diagnosis. Please verify visible leaf symptoms against the checklist before applying remedies."
        chemical_remedies = list(primary_info.get("chemical_remedies", []))
        retake_guidelines = None

    else:
        # Safety Refusal State
        triage_level = "UNCERTAIN"
        status_color = "ROSE_RED"
        action_guidance = (
            f"Confidence is only {top1_conf * 100:.1f}%, below the 60% safety threshold. "
            "To prevent crop damage from incorrect pesticide application, chemical recommendations are locked. "
            "Please retake the photo using the guidelines below."
        )
        # CRITICAL HCI SAFETY RULE: Strip chemical remedies on uncertain images!
        chemical_remedies = []
        retake_guidelines = RETAKE_TIPS

    details = DiseaseDetails(
        display_name=primary_display_name,
        crop=primary_info.get("crop", "Tomato"),
        pathogen=primary_info.get("pathogen", "Unknown"),
        urgency=primary_info.get("urgency", "Medium"),
        symptoms=list(primary_info.get("symptoms", [])),
        organic_remedies=list(primary_info.get("organic_remedies", [])),
        chemical_remedies=chemical_remedies,
        prevention=list(primary_info.get("prevention", []))
    )

    return PredictionResponse(
        success=True,
        filename=filename,
        latency_ms=round(latency_ms, 1),
        triage_level=triage_level,
        status_color=status_color,
        confidence=round(top1_conf, 4),
        confidence_pct=f"{top1_conf * 100:.1f}%",
        predicted_class=top1_class,
        display_name=primary_display_name,
        top3_predictions=top3_list,
        action_guidance=action_guidance,
        details=details,
        retake_guidelines=retake_guidelines
    )
