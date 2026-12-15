from backend.app import config
from backend.app.api.schemas import AnalysisView, CropName, DiseaseDetails, PredictionResponse, TopPrediction

RETAKE_TIPS = [
    "Show one supported leaf.",
    "Use indirect daylight and a simple background.",
    "Tap the leaf to focus before taking the photo.",
]


def details(label: str, profiles: dict) -> DiseaseDetails:
    crop, condition = label.split("___")
    info = profiles.get(label, {})
    return DiseaseDetails(
        crop=crop.replace("_", " "),
        display_name=condition.replace("_", " "),
        pathogen=info.get("pathogen", "Unknown"),
        urgency=info.get("urgency", "Unknown"),
        symptoms=info.get("symptoms", []),
        prevention=info.get("prevention", []),
        organic_remedies=[], chemical_remedies=[],
    )


def build_calibrated_response(
    result: dict,
    profiles: dict,
    *,
    expected_crop: CropName | None = None,
    view: AnalysisView = "full",
) -> PredictionResponse:
    label = result["raw_top1_class"]
    score = result["confidence"]
    # The reference decides BEFORE rounding its confidence for display.
    reason = result["decision_reason"]
    if reason is None and expected_crop is not None and result["crop"] != expected_crop:
        reason = "crop_mismatch"
    accepted = reason is None
    if not accepted:
        level, color = "UNCERTAIN", "ROSE_RED"
        guidance = {
            "crop_mismatch": "The model matched a different crop. Check your selection or take a clearer photo.",
            "views_disagree": "The closer views disagree. Try a new photo of one leaf.",
            "out_of_scope": "The model could not identify a supported leaf in this photo.",
            "low_confidence": "The model did not find a strong enough match.",
        }[reason]
    elif score < config.HIGH_CONFIDENCE_THRESHOLD:
        level, color = "MODERATE", "AMBER_YELLOW"
        guidance = "Compare visible symptoms before drawing conclusions."
    else:
        level, color = "HIGH", "EMERALD_GREEN"
        guidance = "A possible match, not a confirmed diagnosis."
    profile = details(label, profiles if accepted else {})
    if not accepted:
        profile.crop = "Unknown"
        profile.display_name = "Unsupported image" if label.startswith("Out_of_Scope___") else "Uncertain"
    return PredictionResponse(
        success=True, filename=result["image"], latency_ms=result["latency_ms"],
        triage_level=level, status_color=color, confidence=score,
        confidence_pct=f"{score:.1%}", predicted_class=label,
        display_name=profile.display_name, details=profile,
        action_guidance=guidance, retake_guidelines=None if accepted else RETAKE_TIPS,
        decision_reason=reason, analysis_view=view,
        top3_predictions=[
            TopPrediction(**item, confidence_pct=f"{item['confidence']:.1%}",
                          display_name=details(item["class_name"], {}).display_name)
            for item in result["top_k"]
        ],
    )
