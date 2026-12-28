"""
Unified Composite Diabetes Risk Index (CDRI) & Clinical Control Score Calculator.

Implements ADA / WHO evidence-based U-shaped clinical risk sub-scores so both
low excursions (hypoglycemia, hypotension, underweight) and high excursions
(hyperglycemia, hypertension, obesity) increase risk appropriately.

Single monotonic relationship:
  - CDRI Score:    [0.0, 1.0] (higher = higher complication risk)
  - Control Score: [0, 100]   = round((1.0 - CDRI) * 100) (higher = better control)
"""

from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

MMOL_TO_MGDL = 18.0182

# Clinical domain weights (sum = 1.00; re-normalized dynamically over available metrics)
CLINICAL_WEIGHTS: Dict[str, float] = {
    "glucose": 0.26,
    "hba1c": 0.20,
    "blood_pressure": 0.14,
    "medication_adherence": 0.14,
    "physical_activity": 0.09,
    "dietary_behaviour": 0.07,
    "bmi": 0.05,
    "reported_symptoms": 0.05,
}


def normalize_glucose_mgdl(level: float, unit: Optional[str]) -> float:
    """Convert mmol/L glucose values to canonical mg/dL."""
    u = (unit or "mg/dL").strip().lower()
    if "mmol" in u:
        return round(float(level) * MMOL_TO_MGDL, 2)
    return float(level)


def is_hba1c_record(type_measurement: Optional[str], unit: Optional[str] = None) -> bool:
    t = (type_measurement or "").strip().lower()
    u = (unit or "").strip().lower()
    return u == "%" or "hba1c" in t or "h1ac" in t or "a1c" in t


def fasting_glucose_risk(mg_dl: float) -> Tuple[float, Optional[str]]:
    """ADA T2D Fasting Target: 80-130 mg/dL. U-shaped risk in [0.0, 1.0]."""
    g = float(mg_dl)
    if g < 54.0:
        return 1.0, f"Severe hypoglycemia alert: fasting glucose {g:.0f} mg/dL (< 54 mg/dL)."
    if g < 70.0:
        return 0.80, f"Hypoglycemia alert: fasting glucose {g:.0f} mg/dL (< 70 mg/dL)."
    if g < 80.0:
        return round(0.15 * (80.0 - g) / 10.0, 4), None
    if g <= 130.0:
        return 0.0, None
    if g <= 180.0:
        return round(0.20 + 0.40 * (g - 130.0) / 50.0, 4), None
    if g <= 250.0:
        return round(0.60 + 0.30 * (g - 180.0) / 70.0, 4), None
    if g < 300.0:
        return round(0.90 + 0.10 * (g - 250.0) / 50.0, 4), None
    return 1.0, f"Severe hyperglycemia alert: fasting glucose {g:.0f} mg/dL (>= 300 mg/dL)."


def postprandial_glucose_risk(mg_dl: float) -> Tuple[float, Optional[str]]:
    """ADA T2D 2-hr Postprandial / Random Target: < 180 mg/dL."""
    g = float(mg_dl)
    if g < 54.0:
        return 1.0, f"Severe hypoglycemia alert: blood glucose {g:.0f} mg/dL (< 54 mg/dL)."
    if g < 70.0:
        return 0.80, f"Hypoglycemia alert: blood glucose {g:.0f} mg/dL (< 70 mg/dL)."
    if g <= 140.0:
        return 0.0, None
    if g < 180.0:
        return round(0.15 * (g - 140.0) / 40.0, 4), None
    if g <= 250.0:
        return round(0.35 + 0.45 * (g - 180.0) / 70.0, 4), None
    if g < 300.0:
        return round(0.80 + 0.20 * (g - 250.0) / 50.0, 4), None
    return 1.0, f"Severe hyperglycemia alert: blood glucose {g:.0f} mg/dL (>= 300 mg/dL)."


def hba1c_risk(hba1c_pct: float) -> Tuple[float, Optional[str]]:
    """ADA T2D HbA1c Target: < 7.0%."""
    h = float(hba1c_pct)
    if h < 7.0:
        return 0.0, None
    if h < 8.0:
        return round(0.25 + 0.30 * (h - 7.0), 4), None
    if h < 9.0:
        return round(0.55 + 0.25 * (h - 8.0), 4), None
    if h < 10.0:
        return round(0.80 + 0.20 * (h - 9.0), 4), None
    return 1.0, f"Severely elevated HbA1c ({h:.1f}% >= 10.0%): urgent clinical review advised."


def blood_pressure_risk(
    systolic: float, diastolic: Optional[float] = None
) -> Tuple[float, Optional[str]]:
    """ADA/ACC T2D Blood Pressure Target: < 130/80 mmHg and >= 90/60 mmHg."""
    sys_v = float(systolic)
    dia_v = float(diastolic) if diastolic is not None else None

    if sys_v < 80.0 or (dia_v is not None and dia_v < 50.0):
        label = f"{sys_v:.0f}/{dia_v:.0f}" if dia_v is not None else f"{sys_v:.0f}"
        return 1.0, f"Severe hypotension alert: blood pressure {label} mmHg."
    if sys_v < 90.0 or (dia_v is not None and dia_v < 60.0):
        label = f"{sys_v:.0f}/{dia_v:.0f}" if dia_v is not None else f"{sys_v:.0f}"
        return 0.70, f"Low blood pressure alert: blood pressure {label} mmHg (< 90/60 mmHg)."
    if sys_v >= 180.0 or (dia_v is not None and dia_v >= 120.0):
        label = f"{sys_v:.0f}/{dia_v:.0f}" if dia_v is not None else f"{sys_v:.0f}"
        return 1.0, f"Hypertensive crisis alert: blood pressure {label} mmHg (>= 180/120 mmHg)."
    if sys_v >= 140.0 or (dia_v is not None and dia_v >= 90.0):
        sys_score = min(0.90, 0.65 + max(0.0, sys_v - 140.0) / 40.0 * 0.25)
        dia_score = (
            min(0.90, 0.65 + max(0.0, dia_v - 90.0) / 30.0 * 0.25)
            if dia_v is not None
            else 0.0
        )
        return round(max(sys_score, dia_score), 4), None
    if sys_v >= 130.0 or (dia_v is not None and dia_v >= 80.0):
        sys_score = 0.30 + max(0.0, sys_v - 130.0) / 10.0 * 0.20
        dia_score = (
            0.30 + max(0.0, dia_v - 80.0) / 10.0 * 0.20 if dia_v is not None else 0.0
        )
        return round(max(sys_score, dia_score), 4), None
    return 0.0, None


def bmi_risk(bmi_val: float) -> Tuple[float, Optional[str]]:
    """WHO BMI Categories: <18.5 Underweight, 18.5-24.9 Normal, 25-29.9 Overweight, >=30 Obese."""
    b = float(bmi_val)
    if b < 16.0:
        return 0.85, f"Severe underweight alert: BMI {b:.1f} kg/m² (< 16.0)."
    if b < 18.5:
        return round(0.35 + 0.50 * (18.5 - b) / 2.5, 4), None
    if b < 25.0:
        return 0.0, None
    if b < 30.0:
        return round(0.20 + 0.25 * (b - 25.0) / 5.0, 4), None
    if b < 35.0:
        return round(0.50 + 0.25 * (b - 30.0) / 5.0, 4), None
    return round(min(0.95, 0.75 + 0.20 * min(1.0, (b - 35.0) / 10.0)), 4), None


def symptom_risk(symptom_score_0_10: float) -> Tuple[float, Optional[str]]:
    """Map symptom severity burden [0.0, 10.0] to risk [0.0, 1.0]."""
    s = float(np.clip(symptom_score_0_10, 0.0, 10.0))
    flag = (
        f"High symptom burden reported ({s:.1f}/10): clinical evaluation recommended."
        if s >= 8.0
        else None
    )
    return round(s / 10.0, 4), flag


def get_cdri_category(cdri_score: float) -> str:
    """
    Canonical CDRI Risk Category:
      - Low:      CDRI < 0.30   (Control Score 70-100: Optimal/Good Control)
      - Moderate: 0.30 <= CDRI < 0.55 (Control Score 46-69: Moderate Control)
      - High:     CDRI >= 0.55  (Control Score 0-45: Needs Attention)
    """
    if cdri_score < 0.30:
        return "Low"
    if cdri_score < 0.55:
        return "Moderate"
    return "High"


def get_control_rating_label(control_score: int) -> str:
    if control_score >= 85:
        return "Optimal Control"
    if control_score >= 70:
        return "Good Control"
    if control_score >= 46:
        return "Moderate Control"
    return "Needs Attention"


def evaluate_clinical_cdri(
    *,
    fasting_glucose: Optional[float] = None,
    postprandial_glucose: Optional[float] = None,
    hba1c: Optional[float] = None,
    systolic_bp: Optional[float] = None,
    diastolic_bp: Optional[float] = None,
    bmi: Optional[float] = None,
    medication_adherence: Optional[float] = None,  # None = Not Applicable (no active Rx)
    dietary_behaviour: Optional[float] = None,
    physical_activity: Optional[float] = None,
    reported_symptoms: Optional[float] = None,  # 0.0 - 10.0
    severe_symptom_flag: bool = False,
    extra_red_flags: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Compute deterministic clinical CDRI [0.0, 1.0], Control Score [0, 100],
    risk classification, sub-scores, data gaps, and clinical red flags.
    """
    sub_risks: Dict[str, float] = {}
    red_flags: List[str] = list(extra_red_flags or [])
    data_gaps: List[str] = []

    has_core_vital = False

    glucose_risks: List[float] = []
    if fasting_glucose is not None:
        r, flag = fasting_glucose_risk(fasting_glucose)
        glucose_risks.append(r)
        has_core_vital = True
        if flag and flag not in red_flags:
            red_flags.append(flag)
    if postprandial_glucose is not None:
        r, flag = postprandial_glucose_risk(postprandial_glucose)
        glucose_risks.append(r)
        has_core_vital = True
        if flag and flag not in red_flags:
            red_flags.append(flag)
    if glucose_risks:
        sub_risks["glucose"] = max(glucose_risks)
    else:
        data_gaps.append("No recent blood glucose readings")

    if hba1c is not None:
        r, flag = hba1c_risk(hba1c)
        sub_risks["hba1c"] = r
        has_core_vital = True
        if flag:
            red_flags.append(flag)
    else:
        data_gaps.append("No HbA1c measurement")

    if systolic_bp is not None:
        r, flag = blood_pressure_risk(systolic_bp, diastolic_bp)
        sub_risks["blood_pressure"] = r
        has_core_vital = True
        if flag:
            red_flags.append(flag)
    else:
        data_gaps.append("No recent blood pressure readings")

    if medication_adherence is not None:
        sub_risks["medication_adherence"] = round(
            1.0 - float(np.clip(medication_adherence, 0.0, 1.0)), 4
        )

    if physical_activity is not None:
        sub_risks["physical_activity"] = round(
            1.0 - float(np.clip(physical_activity, 0.0, 1.0)), 4
        )
    else:
        data_gaps.append("No physical activity logs in window")

    if dietary_behaviour is not None:
        sub_risks["dietary_behaviour"] = round(
            1.0 - float(np.clip(dietary_behaviour, 0.0, 1.0)), 4
        )
    else:
        data_gaps.append("No meal logs in window")

    if bmi is not None:
        r, flag = bmi_risk(bmi)
        sub_risks["bmi"] = r
        if flag:
            red_flags.append(flag)
    else:
        data_gaps.append("No body measurement (BMI)")

    if reported_symptoms is not None:
        r, flag = symptom_risk(reported_symptoms)
        sub_risks["reported_symptoms"] = r
        if flag:
            red_flags.append(flag)

    if severe_symptom_flag and not any("symptom" in f.lower() for f in red_flags):
        red_flags.append("Severe symptom (5/5) reported: consult a healthcare clinician promptly.")

    if not has_core_vital:
        return {
            "insufficient_data": True,
            "cdri_score": None,
            "control_score": None,
            "risk_level": "Insufficient Data",
            "rating_label": "No Data Yet",
            "sub_risks": sub_risks,
            "red_flags": red_flags,
            "data_gaps": data_gaps,
            "completeness": round(len(sub_risks) / len(CLINICAL_WEIGHTS), 2),
        }

    # Re-normalize weights across available indicators only
    total_weight = sum(CLINICAL_WEIGHTS[k] for k in sub_risks)
    cdri = sum(sub_risks[k] * (CLINICAL_WEIGHTS[k] / total_weight) for k in sub_risks)
    cdri = float(np.clip(cdri, 0.0, 1.0))

    # Safety red-flag override: acute dangers can never produce Low/Good scores
    if red_flags:
        cdri = max(cdri, 0.70)

    cdri_rounded = round(cdri, 4)
    control_score = int(round((1.0 - cdri_rounded) * 100))
    if red_flags:
        control_score = min(control_score, 30)
    control_score = max(0, min(100, control_score))

    risk_level = "High" if red_flags else get_cdri_category(cdri_rounded)
    rating_label = get_control_rating_label(control_score)

    return {
        "insufficient_data": False,
        "cdri_score": cdri_rounded,
        "control_score": control_score,
        "risk_level": risk_level,
        "rating_label": rating_label,
        "sub_risks": sub_risks,
        "red_flags": red_flags,
        "data_gaps": data_gaps,
        "completeness": round(len(sub_risks) / len(CLINICAL_WEIGHTS), 2),
    }


def calculate_cdri_score(record: dict) -> float:
    """
    Calculate continuous CDRI score in [0.0, 1.0].

    Automatically handles both raw clinical monitoring dictionaries (preferred)
    and legacy pre-normalized [0, 1] feature dictionaries for backward compatibility.
    """
    g_raw = record.get("fasting_blood_glucose")
    h_raw = record.get("hba1c")
    bp_raw = record.get("blood_pressure")
    bmi_raw = record.get("bmi")
    sss_raw = record.get("reported_symptoms")

    # Detect raw clinical units vs legacy [0, 1] pre-normalized inputs
    is_raw = (
        (g_raw is not None and float(g_raw) > 2.0)
        or (h_raw is not None and float(h_raw) > 2.0)
        or (bp_raw is not None and float(bp_raw) > 2.0)
        or (bmi_raw is not None and float(bmi_raw) > 2.0)
    )
    if is_raw:
        result = evaluate_clinical_cdri(
            fasting_glucose=float(g_raw) if g_raw is not None else None,
            hba1c=float(h_raw) if h_raw is not None else None,
            systolic_bp=float(bp_raw) if bp_raw is not None else None,
            diastolic_bp=(
                float(record["diastolic_bp"])
                if record.get("diastolic_bp") is not None
                else None
            ),
            bmi=float(bmi_raw) if bmi_raw is not None else None,
            medication_adherence=(
                float(record["medication_adherence"])
                if record.get("medication_adherence") is not None
                else None
            ),
            dietary_behaviour=(
                float(record["dietary_behaviour"])
                if record.get("dietary_behaviour") is not None
                else None
            ),
            physical_activity=(
                float(record["physical_activity"])
                if record.get("physical_activity") is not None
                else None
            ),
            reported_symptoms=float(sss_raw) if sss_raw is not None else None,
        )
        return float(result["cdri_score"] if result["cdri_score"] is not None else 0.5)

    # Legacy pre-normalized [0, 1] path using clinical weights
    g_f = float(np.clip(record.get("fasting_blood_glucose", 0.5), 0.0, 1.0))
    h = float(np.clip(record.get("hba1c", 0.5), 0.0, 1.0))
    bp = float(np.clip(record.get("blood_pressure", 0.5), 0.0, 1.0))
    bmi = float(np.clip(record.get("bmi", 0.5), 0.0, 1.0))
    sss = float(np.clip(record.get("reported_symptoms", 0.5), 0.0, 1.0))
    mas = float(np.clip(record.get("medication_adherence", 0.5), 0.0, 1.0))
    dcs = float(np.clip(record.get("dietary_behaviour", 0.5), 0.0, 1.0))
    ecs = float(np.clip(record.get("physical_activity", 0.5), 0.0, 1.0))

    weighted = (
        g_f * CLINICAL_WEIGHTS["glucose"]
        + h * CLINICAL_WEIGHTS["hba1c"]
        + bp * CLINICAL_WEIGHTS["blood_pressure"]
        + (1.0 - mas) * CLINICAL_WEIGHTS["medication_adherence"]
        + (1.0 - ecs) * CLINICAL_WEIGHTS["physical_activity"]
        + (1.0 - dcs) * CLINICAL_WEIGHTS["dietary_behaviour"]
        + bmi * CLINICAL_WEIGHTS["bmi"]
        + sss * CLINICAL_WEIGHTS["reported_symptoms"]
    )
    return float(np.clip(round(weighted, 4), 0.0, 1.0))


def add_cdri_to_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Calculates and appends cdri_score column to a raw or normalized DataFrame."""
    df_out = df.copy()
    df_out["cdri_score"] = [
        calculate_cdri_score(row.to_dict()) for _, row in df_out.iterrows()
    ]
    return df_out
