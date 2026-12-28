"""
Feature mapping module for DiaCare ML pipeline.
Standardizes column names and attributes across source datasets.
"""

# Canonical feature names used throughout the research
CANONICAL_FEATURES = [
    "fasting_blood_glucose",
    "hba1c",
    "medication_adherence",
    "dietary_behaviour",
    "physical_activity",
    "blood_pressure",
    "bmi",
    "reported_symptoms",
]

TARGET_COLUMN = "risk_level"

# Mapping dictionary for aliases or alternative column names
COLUMN_MAPPING = {
    "glucose": "fasting_blood_glucose",
    "blood_glucose": "fasting_blood_glucose",
    "fasting_glucose": "fasting_blood_glucose",
    "hba1c_level": "hba1c",
    "med_adherence": "medication_adherence",
    "adherence": "medication_adherence",
    "diet_compliance": "dietary_behaviour",
    "diet": "dietary_behaviour",
    "exercise": "physical_activity",
    "exercise_compliance": "physical_activity",
    "activity": "physical_activity",
    "sys_bp": "blood_pressure",
    "bp": "blood_pressure",
    "body_mass_index": "bmi",
    "symptoms": "reported_symptoms",
    "symptom_score": "reported_symptoms",
    "target": "risk_level",
    "complication_risk": "risk_level",
}

def map_dataframe_columns(df):
    """
    Maps input dataframe columns to canonical DiaCare feature names.
    Returns renamed DataFrame.
    """
    df = df.copy()
    rename_dict = {}
    for col in df.columns:
        col_lower = col.strip().lower()
        if col_lower in COLUMN_MAPPING:
            rename_dict[col] = COLUMN_MAPPING[col_lower]
        elif col in COLUMN_MAPPING:
            rename_dict[col] = COLUMN_MAPPING[col]
    return df.rename(columns=rename_dict)
