from fastapi import APIRouter, Depends, HTTPException, status, Response
from sqlalchemy.orm import Session
from database import get_db
import models, schemas
from auth import get_current_user, require_role, get_password_hash, verify_password, create_access_token

import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Attempt to load the triage model from the ml/ folder
# ---------------------------------------------------------------------------
_triage_model_available = False
triage_model = None

try:
    _ml_path = Path(__file__).resolve().parent.parent.parent / "ml"
    if str(_ml_path) not in sys.path:
        sys.path.insert(0, str(_ml_path))
    import triage_model  # type: ignore
    _triage_model_available = True
except Exception as _import_err:
    # Model not available — fallback responses will be used
    _triage_model_available = False

# ---------------------------------------------------------------------------
# Router
# ---------------------------------------------------------------------------
router = APIRouter(
    prefix="/api/ml",
    tags=["Machine Learning"],
)


# ---------------------------------------------------------------------------
# Schemas (inline, in case shared schemas don't yet define these)
# ---------------------------------------------------------------------------
from pydantic import BaseModel, Field
from typing import Dict, Optional


class MLPredictRequest(BaseModel):
    symptoms: str = Field(..., min_length=1, description="Free-text description of patient symptoms")


class MLPredictResponse(BaseModel):
    department: str
    confidence: float
    all_scores: Dict[str, float]
    fallback: bool = False


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@router.post(
    "/predict-department",
    response_model=MLPredictResponse,
    summary="Predict the most suitable department based on patient symptoms",
    description=(
        "Accepts a free-text symptom description and returns the recommended "
        "hospital department along with a confidence score and scores for all "
        "departments. No authentication required."
    ),
    status_code=status.HTTP_200_OK,
)
def predict_department(payload: MLPredictRequest):
    """
    POST /api/ml/predict-department

    - **symptoms**: Free-text description of the patient's symptoms.

    Returns the predicted department, confidence (0–1), and a score mapping
    for every department the model evaluated.

    If the ML model is unavailable a graceful fallback response is returned
    (HTTP 200) with ``fallback=true`` so the caller can decide how to handle it.
    """
    if not _triage_model_available or triage_model is None:
        # Graceful fallback — model not loaded
        return MLPredictResponse(
            department="General Medicine",
            confidence=0.0,
            all_scores={"General Medicine": 0.0},
            fallback=True,
        )

    try:
        result = triage_model.predict(payload.symptoms)

        # triage_model.predict() is expected to return either:
        #   • a dict  {"department": str, "confidence": float, "all_scores": dict}
        #   • or a tuple/list (department, confidence, all_scores)
        if isinstance(result, dict):
            department: str = result.get("department", "General Medicine")
            confidence: float = float(result.get("confidence", 0.0))
            all_scores: Dict[str, float] = result.get("all_scores", {department: confidence})
        elif isinstance(result, (list, tuple)) and len(result) >= 3:
            department = str(result[0])
            confidence = float(result[1])
            all_scores = dict(result[2])
        elif isinstance(result, (list, tuple)) and len(result) == 2:
            department = str(result[0])
            confidence = float(result[1])
            all_scores = {department: confidence}
        else:
            # Unexpected return type — treat as fallback
            return MLPredictResponse(
                department="General Medicine",
                confidence=0.0,
                all_scores={"General Medicine": 0.0},
                fallback=True,
            )

        return MLPredictResponse(
            department=department,
            confidence=confidence,
            all_scores=all_scores,
            fallback=False,
        )

    except Exception as exc:
        # Log the error but do not crash — return a safe fallback
        # In production you would use a proper logger here
        print(f"[ml_router] triage_model.predict() raised an exception: {exc}")
        return MLPredictResponse(
            department="General Medicine",
            confidence=0.0,
            all_scores={"General Medicine": 0.0},
            fallback=True,
        )
