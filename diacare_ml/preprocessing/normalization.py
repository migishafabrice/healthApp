"""
Min-Max Normalization module for DiaCare ML pipeline.
Formula: X' = (X - X_min) / (X_max - X_min)
Maps continuous monitoring variables into interval [0, 1].
"""

import pandas as pd
import numpy as np
import joblib

# Default reference bounds for research monitoring variables
DEFAULT_BOUNDS = {
    "fasting_blood_glucose": {"min": 60.0, "max": 300.0},
    "hba1c": {"min": 4.0, "max": 14.0},
    "medication_adherence": {"min": 0.0, "max": 1.0},
    "dietary_behaviour": {"min": 0.0, "max": 1.0},
    "physical_activity": {"min": 0.0, "max": 1.0},
    "blood_pressure": {"min": 60.0, "max": 200.0},
    "bmi": {"min": 15.0, "max": 50.0},
    "reported_symptoms": {"min": 0.0, "max": 10.0},
}

class DiaCareMinMaxScaler:
    """
    Reproducible Min-Max Scaler tailored for DiaCare patient monitoring variables.
    Formula: X_scaled = (X - X_min) / (X_max - X_min)
    """
    def __init__(self, feature_bounds=None):
        self.bounds = feature_bounds or {}

    def fit(self, df: pd.DataFrame, feature_cols=None):
        """Fit feature minimum and maximum bounds from training DataFrame."""
        cols = feature_cols or [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
        for col in cols:
            col_min = float(df[col].min())
            col_max = float(df[col].max())
            # Avoid division by zero if min == max
            if col_max == col_min:
                col_max = col_min + 1.0
            self.bounds[col] = {"min": col_min, "max": col_max}
        return self

    def transform(self, df: pd.DataFrame, feature_cols=None) -> pd.DataFrame:
        """Apply Min-Max normalization to specified columns. Preserves original DataFrame."""
        df_scaled = df.copy()
        cols = feature_cols or list(self.bounds.keys())
        
        for col in cols:
            if col in df_scaled.columns and col in self.bounds:
                b_min = self.bounds[col]["min"]
                b_max = self.bounds[col]["max"]
                scaled_vals = (df_scaled[col] - b_min) / (b_max - b_min)
                # Clip to [0, 1] range to handle extreme test values
                df_scaled[col] = np.clip(scaled_vals, 0.0, 1.0)
                
        return df_scaled

    def fit_transform(self, df: pd.DataFrame, feature_cols=None) -> pd.DataFrame:
        """Fit bounds and return normalized DataFrame."""
        self.fit(df, feature_cols)
        return self.transform(df, feature_cols)

    def transform_dict(self, record: dict) -> dict:
        """Normalize a single patient dictionary input."""
        normalized = {}
        for col, val in record.items():
            if col in self.bounds:
                b_min = self.bounds[col]["min"]
                b_max = self.bounds[col]["max"]
                val_float = float(val)
                scaled_val = (val_float - b_min) / (b_max - b_min)
                normalized[col] = float(np.clip(scaled_val, 0.0, 1.0))
            else:
                normalized[col] = val
        return normalized

    def save(self, filepath: str):
        """Serialize fitted scaler to disk."""
        joblib.dump(self, filepath)

    @classmethod
    def load(cls, filepath: str):
        """Load fitted scaler from disk."""
        return joblib.load(filepath)
