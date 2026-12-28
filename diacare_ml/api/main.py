"""
FastAPI application serving DiaCare Machine Learning & Decision Support Endpoint.
API Endpoint: POST /predict-risk (Advisory ML + Deterministic Clinical Decision Support)
"""

import logging
import math
import os
import secrets
from contextlib import asynccontextmanager
from typing import Dict, List, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, status
from pydantic import BaseModel, Field, field_validator

from diacare_ml.decision_support.recommendation_engine import generate_recommendations
from diacare_ml.model.predict import DiaCarePredictor

logger = logging.getLogger(__name__)
predictor: Optional[DiaCarePredictor] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global predictor
    try:
        predictor = DiaCarePredictor()
        logger.info("DiaCare ML Predictor initialized successfully.")
    except Exception as exc:
        logger.warning("Predictor failed to initialize on startup (%s)", type(exc).__name__)
    yield


app = FastAPI(
    title="DiaCare Machine Learning & Decision Support API",
    description="Advisory ML and rule-based decision support for Type 2 Diabetes self-management.",
    version="2.0.0",
    lifespan=lifespan,
)


def verify_api_key(x_api_key: Optional[str] = Header(default=None)) -> None:
    """Enforce API key header whenever DIACARE_ML_API_KEY is configured."""
    expected = os.getenv("DIACARE_ML_API_KEY", "").strip()
    if not expected:
        return
    if not x_api_key or not secrets.compare_digest(x_api_key, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key",
        )


class PatientMonitoringData(BaseModel):
    fasting_blood_glucose: float = Field(
        ..., ge=20.0, le=800.0, json_schema_extra={"example": 135.0}
    )
    hba1c: float = Field(..., ge=3.0, le=20.0, json_schema_extra={"example": 7.2})
    medication_adherence: float = Field(
        ..., ge=0.0, le=1.0, json_schema_extra={"example": 0.85}
    )
    dietary_behaviour: float = Field(
        ..., ge=0.0, le=1.0, json_schema_extra={"example": 0.70}
    )
    physical_activity: float = Field(
        ..., ge=0.0, le=1.0, json_schema_extra={"example": 0.60}
    )
    blood_pressure: float = Field(
        ..., ge=40.0, le=300.0, json_schema_extra={"example": 128.0}
    )
    diastolic_bp: Optional[float] = Field(
        default=None, ge=20.0, le=200.0, json_schema_extra={"example": 80.0}
    )
    bmi: float = Field(..., ge=10.0, le=90.0, json_schema_extra={"example": 26.5})
    reported_symptoms: float = Field(
        ..., ge=0.0, le=10.0, json_schema_extra={"example": 2.0}
    )

    @field_validator(
        "fasting_blood_glucose",
        "hba1c",
        "medication_adherence",
        "dietary_behaviour",
        "physical_activity",
        "blood_pressure",
        "diastolic_bp",
        "bmi",
        "reported_symptoms",
    )
    @classmethod
    def _ensure_finite(cls, value: Optional[float]) -> Optional[float]:
        if value is not None and not math.isfinite(value):
            raise ValueError("Input must be a finite numeric value")
        return value


class RecommendationItem(BaseModel):
    category: str
    priority: str
    action: str
    rationale: str


class RiskPredictionResponse(BaseModel):
    cdri_score: float
    control_score: Optional[int] = None
    risk_level: str
    advisory_ml_risk_level: Optional[str] = None
    is_advisory: bool = True
    probabilities: Dict[str, float]
    red_flags: List[str] = Field(default_factory=list)
    explanations: List[str]
    recommendations: List[RecommendationItem]


@app.get("/")
def read_root():
    return {
        "system": "DiaCare Machine Learning Engine",
        "status": "operational",
        "model_loaded": predictor is not None,
    }


@app.post(
    "/predict-risk",
    response_model=RiskPredictionResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(verify_api_key)],
)
def predict_risk(data: PatientMonitoringData):
    """
    Calculate clinical CDRI score, run advisory Random Forest risk classification,
    and return personalized decision-support recommendations.
    """
    global predictor
    if predictor is None:
        try:
            predictor = DiaCarePredictor()
        except Exception as exc:
            logger.error("Model load failure (%s)", type(exc).__name__)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Prediction service temporarily unavailable.",
            )

    try:
        input_dict = data.model_dump()
        prediction_output = predictor.predict_risk(input_dict)
        decision_support_output = generate_recommendations(prediction_output)

        return RiskPredictionResponse(
            cdri_score=prediction_output["cdri_score"],
            control_score=prediction_output.get("control_score"),
            risk_level=prediction_output["risk_level"],
            advisory_ml_risk_level=prediction_output.get("advisory_ml_risk_level"),
            is_advisory=True,
            probabilities=prediction_output["probabilities"],
            red_flags=decision_support_output.get("red_flags", []),
            explanations=decision_support_output["explanations"],
            recommendations=[
                RecommendationItem(**rec)
                for rec in decision_support_output["recommendations"]
            ],
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    except Exception as exc:
        logger.error("Prediction error (%s)", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to compute risk prediction.",
        )
