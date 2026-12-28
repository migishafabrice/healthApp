"""
Data cleaning and quality module for DiaCare ML.
Handles duplicates, missing values, median imputation, and IQR outlier detection.
"""

import pandas as pd
import numpy as np
from diacare_ml.preprocessing.feature_mapping import CANONICAL_FEATURES

# Physiological columns where 0 is physiologically invalid
PHYSIOLOGICAL_COLS = ["fasting_blood_glucose", "hba1c", "blood_pressure", "bmi"]

def check_duplicates(df: pd.DataFrame) -> dict:
    """Detect duplicate records in dataset."""
    dup_count = df.duplicated().sum()
    return {
        "total_records": len(df),
        "duplicate_records": int(dup_count),
        "duplicate_percentage": round(float(dup_count / len(df) * 100), 2)
    }

def inspect_dataset(df: pd.DataFrame) -> dict:
    """
    Detailed initial inspection of the raw dataset:
    column names, data types, record count, missing values, duplicates, 
    min/max for numerical, unique values for categorical, target distribution.
    """
    inspection = {
        "number_of_records": len(df),
        "columns": list(df.columns),
        "data_types": {col: str(dtype) for col, dtype in df.dtypes.items()},
        "missing_values": {col: int(count) for col, count in df.isnull().sum().items()},
        "duplicate_records": int(df.duplicated().sum()),
        "numerical_min_max": {},
        "categorical_unique": {},
        "target_distribution": {}
    }
    
    for col in df.columns:
        if pd.api.types.is_numeric_dtype(df[col]):
            inspection["numerical_min_max"][col] = {
                "min": float(df[col].min()),
                "max": float(df[col].max())
            }
        else:
            inspection["categorical_unique"][col] = [str(val) for val in df[col].unique()]
            
    if "risk_level" in df.columns:
        inspection["target_distribution"] = {
            str(k): int(v) for k, v in df["risk_level"].value_counts().to_dict().items()
        }
        
    return inspection

def handle_missing_values(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """
    Handles missing values and invalid 0 values in physiological columns.
    Replaces invalid 0s with NaN, then performs median imputation per class/column.
    Returns cleaned DataFrame and a report dict documenting affected record counts.
    """
    df_clean = df.copy()
    report = {"replaced_zero_counts": {}, "imputed_values": {}}
    
    for col in PHYSIOLOGICAL_COLS:
        if col in df_clean.columns:
            zero_mask = (df_clean[col] == 0)
            zero_count = int(zero_mask.sum())
            report["replaced_zero_counts"][col] = zero_count
            if zero_count > 0:
                df_clean.loc[zero_mask, col] = np.nan
                
    # Median Imputation for missing values
    for col in df_clean.select_dtypes(include=[np.number]).columns:
        null_count = int(df_clean[col].isnull().sum())
        if null_count > 0:
            median_val = float(df_clean[col].median())
            df_clean[col] = df_clean[col].fillna(median_val)
            report["imputed_values"][col] = {
                "count": null_count,
                "imputed_median": median_val
            }
            
    return df_clean, report

def examine_iqr_outliers(df: pd.DataFrame) -> dict:
    """
    Examines numerical outliers using Interquartile Range (IQR) method:
    IQR = Q3 - Q1
    Lower bound = Q1 - 1.5 * IQR
    Upper bound = Q3 + 1.5 * IQR
    Reports affected record counts per column without silently deleting observations.
    """
    outlier_report = {}
    numeric_cols = df.select_dtypes(include=[np.number]).columns
    
    for col in numeric_cols:
        q1 = df[col].quantile(0.25)
        q3 = df[col].quantile(0.75)
        iqr = q3 - q1
        lower_bound = q1 - 1.5 * iqr
        upper_bound = q3 + 1.5 * iqr
        
        outliers_mask = (df[col] < lower_bound) | (df[col] > upper_bound)
        outlier_count = int(outliers_mask.sum())
        
        outlier_report[col] = {
            "Q1": round(float(q1), 4),
            "Q3": round(float(q3), 4),
            "IQR": round(float(iqr), 4),
            "lower_bound": round(float(lower_bound), 4),
            "upper_bound": round(float(upper_bound), 4),
            "outlier_count": outlier_count,
            "outlier_percentage": round(float(outlier_count / len(df) * 100), 2)
        }
        
    return outlier_report
