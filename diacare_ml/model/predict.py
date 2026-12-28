"""
DiaCare Unified Prediction Pipeline Module.

Combines:
  1. Primary deterministic clinical CDRI & Control Score (ADA/WHO U-shaped rules + red flags)
  2. Advisory Random Forest complication risk classifier & class probabilities
"""

import json
import math
import os
from typing import Any, Dict

import joblib
import pandas as pd

from diacare_ml.cdri.cdri_calculator import evaluate_clinical_cdri
from diacare_ml.preprocessing.feature_mapping import CANONICAL_FEATURES, COLUMN_MAPPING

MODEL_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_MODEL_PATH = os.path.join(MODEL_DIR, "random_forest.joblib")
DEFAULT_SCALER_PATH = os.path.join(MODEL_DIR, "scaler.joblib")
DEFAULT_CONFIG_PATH = os.path.join(MODEL_DIR, "feature_config.json")

_PHYSIOLOGICAL_RANGES = {
    "fasting_blood_glucose": (20.0, 800.0),
    "hba1c": (3.0, 20.0),
    "medication_adherence": (0.0, 1.0),
    "dietary_behaviour": (0.0, 1.0),
    "physical_activity": (0.0, 1.0),
    "blood_pressure": (40.0, 300.0),
    "bmi": (10.0, 90.0),
    "reported_symptoms": (0.0, 10.0),
}


class DiaCarePredictor:
    """
    Production prediction pipeline returning primary deterministic clinical scoring
    alongside advisory Random Forest risk probabilities.
    """

    def __init__(
        self,
        model_path: str = DEFAULT_MODEL_PATH,
        scaler_path: str = DEFAULT_SCALER_PATH,
        config_path: str = DEFAULT_CONFIG_PATH,
    ):
        if not os.path.exists(model_path):
            raise FileNotFoundError(
                f"Trained model not found at {model_path}. Run training first."
            )

        self.model = joblib.load(model_path)
        self.scaler = joblib.load(scaler_path)

        with open(config_path, "r", encoding="utf-8") as f:
            self.config = json.load(f)

        self.classes = list(self.model.classes_)
        self.canonical_features = self.config["canonical_features"]
        self.input_features = self.config["all_input_features"]
        self.train_medians = self.config.get("train_medians", {})

    def validate_input(self, raw_input: dict) -> Dict[str, Any]:
        """Validate canonical numeric ranges without fabricating missing clinical vitals."""
        validated: Dict[str, Any] = {}
        for k, v in raw_input.items():
            if v is None:
                continue
            k_clean = str(k).strip().lower()
            if k_clean == "diastolic_bp":
                val_f = float(v)
                if not math.isfinite(val_f) or not (20.0 <= val_f <= 200.0):
                    raise ValueError(f"Invalid diastolic_bp value '{v}'.")
                validated["diastolic_bp"] = val_f
                continue
            canonical_k = COLUMN_MAPPING.get(k_clean, k_clean)
            if canonical_k in CANONICAL_FEATURES:
                try:
                    val_f = float(v)
                except (ValueError, TypeError) as exc:
                    raise ValueError(
                        f"Invalid numerical value '{v}' for feature '{k}'."
                    ) from exc
                if not math.isfinite(val_f):
                    raise ValueError(f"Non-finite value '{v}' for feature '{k}'.")
                lo, hi = _PHYSIOLOGICAL_RANGES[canonical_k]
                if not (lo <= val_f <= hi):
                    raise ValueError(
                        f"Feature '{canonical_k}' value {val_f} outside valid range [{lo}, {hi}]."
                    )
                validated[canonical_k] = val_f

        if not any(
            k in validated for k in ("fasting_blood_glucose", "hba1c", "blood_pressure")
        ):
            raise ValueError(
                "At least one core vital (fasting_blood_glucose, hba1c, or blood_pressure) is required."
            )
        return validated

    def predict_risk(self, patient_data: dict) -> dict:
        """
        Compute primary deterministic clinical CDRI + Control Score, plus
        advisory Random Forest classification & probabilities.
        """
        valid_input = self.validate_input(patient_data)

        # 1. Primary Deterministic Clinical Scoring (ADA/WHO U-shaped + Red Flags)
        clinical = evaluate_clinical_cdri(
            fasting_glucose=valid_input.get("fasting_blood_glucose"),
            hba1c=valid_input.get("hba1c"),
            systolic_bp=valid_input.get("blood_pressure"),
            diastolic_bp=valid_input.get("diastolic_bp"),
            bmi=valid_input.get("bmi"),
            medication_adherence=valid_input.get("medication_adherence"),
            dietary_behaviour=valid_input.get("dietary_behaviour"),
            physical_activity=valid_input.get("physical_activity"),
            reported_symptoms=valid_input.get("reported_symptoms"),
        )

        # 2. Advisory ML Inference (fill missing ML inputs strictly from training medians)
        ml_ready = {}
        for feat in CANONICAL_FEATURES:
            if feat in valid_input:
                ml_ready[feat] = valid_input[feat]
            elif feat in self.train_medians:
                ml_ready[feat] = float(self.train_medians[feat])
            else:
                b = self.scaler.bounds.get(feat, {"min": 0.0, "max": 1.0})
                ml_ready[feat] = b["min"] + (b["max"] - b["min"]) * 0.5

        normalized_input = self.scaler.transform_dict(ml_ready)
        if "cdri_score" in self.input_features:
            normalized_input["cdri_score"] = clinical["cdri_score"]

        feature_vector = [normalized_input[feat] for feat in self.input_features]
        X_df = pd.DataFrame([feature_vector], columns=self.input_features)

        advisory_ml_risk = str(self.model.predict(X_df)[0])
        probs = self.model.predict_proba(X_df)[0]
        prob_dict = {
            str(cls_name): round(float(prob_val), 4)
            for cls_name, prob_val in zip(self.classes, probs)
        }

        return {
            "cdri_score": clinical["cdri_score"],
            "control_score": clinical["control_score"],
            "risk_level": clinical["risk_level"],  # Primary deterministic clinical risk
            "rating_label": clinical["rating_label"],
            "red_flags": clinical["red_flags"],
            "data_gaps": clinical["data_gaps"],
            "sub_risks": clinical["sub_risks"],
            "advisory_ml_risk_level": advisory_ml_risk,
            "is_advisory": True,
            "probabilities": prob_dict,
            "patient_monitoring_summary": valid_input,
            "normalized_features": {k: round(float(v), 4) for k, v in normalized_input.items()},
        }


def predict_patient_risk(patient_data: dict) -> dict:
    """Convenience function to instantiate predictor and run prediction."""
    predictor = DiaCarePredictor()
    return predictor.predict_risk(patient_data)
