"""
Isolated Automated Test Suite for DiaCare ML, Clinical Scoring & Decision Support.
All training/artifact tests write exclusively to tmp_path (zero mutation of repo artifacts).
"""

import os

import pytest
from fastapi.testclient import TestClient

from diacare_ml.api.main import app
from diacare_ml.cdri.cdri_calculator import (
    calculate_cdri_score,
    evaluate_clinical_cdri,
    get_cdri_category,
    normalize_glucose_mgdl,
)
from diacare_ml.data.generate_dataset import generate_diacare_dataset
from diacare_ml.decision_support.recommendation_engine import generate_recommendations
from diacare_ml.model.evaluate import evaluate_diacare_model
from diacare_ml.model.predict import DiaCarePredictor
from diacare_ml.model.train import train_diacare_model
from diacare_ml.preprocessing.cleaning import (
    check_duplicates,
    examine_iqr_outliers,
    handle_missing_values,
)
from diacare_ml.preprocessing.normalization import DEFAULT_BOUNDS, DiaCareMinMaxScaler


@pytest.fixture(scope="module")
def isolated_model_env(tmp_path_factory):
    base = tmp_path_factory.mktemp("diacare_ml_test")
    raw_csv = str(base / "diabetes_raw.csv")
    proc_csv = str(base / "diabetes_processed.csv")
    model_dir = str(base / "model")

    df = generate_diacare_dataset(output_raw_path=raw_csv, n_samples=600, seed=42)
    train_res = train_diacare_model(
        raw_data_path=raw_csv,
        processed_data_path=proc_csv,
        model_output_dir=model_dir,
    )
    eval_res = evaluate_diacare_model(
        train_result=train_res,
        model_output_dir=model_dir,
        save_artifacts=True,
    )
    return {
        "df": df,
        "train_res": train_res,
        "eval_res": eval_res,
        "model_dir": model_dir,
    }


def test_dataset_and_preprocessing(isolated_model_env):
    df = isolated_model_env["df"]
    assert len(df) == 600
    assert set(df["risk_level"].unique()) == {"Low", "Moderate", "High"}

    dup_info = check_duplicates(df)
    assert dup_info["duplicate_records"] == 0

    df_cleaned, _ = handle_missing_values(df)
    assert df_cleaned.isnull().sum().sum() == 0

    iqr_report = examine_iqr_outliers(df_cleaned)
    assert "fasting_blood_glucose" in iqr_report

    scaler = DiaCareMinMaxScaler(feature_bounds=DEFAULT_BOUNDS)
    feature_cols = [c for c in df.columns if c != "risk_level"]
    df_scaled = scaler.transform(df_cleaned, feature_cols=feature_cols)
    for col in feature_cols:
        assert df_scaled[col].min() >= 0.0
        assert df_scaled[col].max() <= 1.0


def test_leak_free_training_and_honest_evaluation(isolated_model_env):
    train_res = isolated_model_env["train_res"]
    eval_res = isolated_model_env["eval_res"]
    cfg = train_res["feature_config"]

    assert "cdri_score" not in cfg["all_input_features"]
    assert len(cfg["all_input_features"]) == 8
    assert eval_res["accuracy"] >= 75.0
    assert eval_res["auc_score"] is not None
    assert 0.80 <= eval_res["auc_score"] <= 1.0
    assert os.path.exists(os.path.join(isolated_model_env["model_dir"], "random_forest.joblib"))


def test_clinical_safety_u_shaped_scoring():
    # Optimal ADA/WHO patient
    opt = evaluate_clinical_cdri(
        fasting_glucose=105.0,
        hba1c=6.3,
        systolic_bp=118.0,
        diastolic_bp=74.0,
        bmi=22.5,
        medication_adherence=0.95,
        dietary_behaviour=0.90,
        physical_activity=1.0,
        reported_symptoms=0.0,
    )
    assert opt["risk_level"] == "Low"
    assert opt["control_score"] >= 85
    assert opt["red_flags"] == []

    # Severe hypoglycemia MUST be High risk with red flag (never Low!)
    hypo = evaluate_clinical_cdri(
        fasting_glucose=48.0,
        hba1c=6.2,
        systolic_bp=118.0,
        diastolic_bp=75.0,
        bmi=22.0,
        medication_adherence=1.0,
        dietary_behaviour=1.0,
        physical_activity=1.0,
        reported_symptoms=0.0,
    )
    assert hypo["risk_level"] == "High"
    assert hypo["control_score"] <= 30
    assert len(hypo["red_flags"]) >= 1

    # Severe hyperglycemia alone (450 mg/dL) MUST NOT get "Good Control"!
    dka = evaluate_clinical_cdri(fasting_glucose=450.0)
    assert dka["risk_level"] == "High"
    assert dka["control_score"] <= 30

    # Hypotension (75/45) MUST trigger red flag
    low_bp = evaluate_clinical_cdri(systolic_bp=75.0, diastolic_bp=45.0)
    assert low_bp["risk_level"] == "High"
    assert len(low_bp["red_flags"]) >= 1

    # Zero core vitals MUST return insufficient_data (never 100/100!)
    empty = evaluate_clinical_cdri(dietary_behaviour=1.0)
    assert empty["insufficient_data"] is True
    assert empty["control_score"] is None

    # mmol/L conversion accuracy
    assert normalize_glucose_mgdl(6.0, "mmol/L") == pytest.approx(108.11, abs=0.1)


def test_decision_support_complete_coverage():
    # Glucose 135 mg/dL must NOT claim "within 80-130"
    res_135 = generate_recommendations(
        {
            "cdri_score": 0.35,
            "control_score": 65,
            "risk_level": "Moderate",
            "probabilities": {"Low": 0.1, "Moderate": 0.8, "High": 0.1},
            "patient_monitoring_summary": {
                "fasting_blood_glucose": 135.0,
                "hba1c": 7.3,
                "blood_pressure": 134.0,
                "diastolic_bp": 84.0,
                "bmi": 32.0,
                "reported_symptoms": 7.0,
                "medication_adherence": None,  # Lifestyle-only patient
                "dietary_behaviour": 0.5,
                "physical_activity": 0.4,
            },
        }
    )
    joined_expl = " ".join(res_135["explanations"]).lower()
    assert "above" in joined_expl
    assert "within the ada" not in joined_expl
    assert "7.3%" in joined_expl
    assert "obese" in joined_expl
    assert "symptom" in joined_expl

    # Hypoglycemia MUST produce Urgent/High hypoglycemia safety recommendation
    res_hypo = generate_recommendations(
        {
            "cdri_score": 0.80,
            "control_score": 20,
            "risk_level": "High",
            "probabilities": {},
            "patient_monitoring_summary": {"fasting_blood_glucose": 50.0},
        }
    )
    cats = {r["category"] for r in res_hypo["recommendations"]}
    assert "Hypoglycemia Safety" in cats


def test_predictor_and_fastapi_validation(isolated_model_env):
    mdir = isolated_model_env["model_dir"]
    predictor = DiaCarePredictor(
        model_path=os.path.join(mdir, "random_forest.joblib"),
        scaler_path=os.path.join(mdir, "scaler.joblib"),
        config_path=os.path.join(mdir, "feature_config.json"),
    )
    out = predictor.predict_risk(
        {
            "fasting_blood_glucose": 145.0,
            "hba1c": 7.5,
            "medication_adherence": 0.70,
            "dietary_behaviour": 0.65,
            "physical_activity": 0.50,
            "blood_pressure": 132.0,
            "bmi": 27.5,
            "reported_symptoms": 3.0,
        }
    )
    assert out["risk_level"] in {"Low", "Moderate", "High"}
    assert 0 <= out["control_score"] <= 100
    assert out["control_score"] == pytest.approx(round((1 - out["cdri_score"]) * 100), abs=1)
    assert sum(out["probabilities"].values()) == pytest.approx(1.0, abs=1e-3)

    # FastAPI rejects invalid out-of-range inputs with 422
    client = TestClient(app)
    bad_resp = client.post(
        "/predict-risk",
        json={
            "fasting_blood_glucose": -50.0,
            "hba1c": 7.2,
            "medication_adherence": 0.85,
            "dietary_behaviour": 0.70,
            "physical_activity": 0.60,
            "blood_pressure": 128.0,
            "bmi": 26.5,
            "reported_symptoms": 2.0,
        },
    )
    assert bad_resp.status_code == 422
