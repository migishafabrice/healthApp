"""
Leak-Free Model Training Module for DiaCare Advisory Random Forest Classifier.

Key safeguards:
  1. Stratified 80/20 train/test split happens BEFORE imputation and scaling (zero leakage).
  2. Uses clinical reference bounds (DEFAULT_BOUNDS) for scaling instead of leaky sample min/max.
  3. Trains strictly on the 8 canonical features (excludes collinear cdri_score proxy).
  4. Computes 5-fold stratified cross-validation on training split for honest generalization metrics.
"""

import json
import os

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split

from diacare_ml.cdri.cdri_calculator import add_cdri_to_dataframe
from diacare_ml.preprocessing.cleaning import (
    PHYSIOLOGICAL_COLS,
    check_duplicates,
    examine_iqr_outliers,
    inspect_dataset,
)
from diacare_ml.preprocessing.feature_mapping import CANONICAL_FEATURES, TARGET_COLUMN
from diacare_ml.preprocessing.normalization import DEFAULT_BOUNDS, DiaCareMinMaxScaler

# Strictly train on the 8 canonical clinical/behavioral features (no target-proxy collinearity)
FEATURE_COLUMNS = list(CANONICAL_FEATURES)


def _fit_train_medians(df_train: pd.DataFrame) -> dict:
    medians = {}
    for col in CANONICAL_FEATURES:
        series = df_train[col].copy()
        if col in PHYSIOLOGICAL_COLS:
            series = series.replace(0, np.nan)
        medians[col] = round(float(series.median()), 4)
    return medians


def _apply_imputation(df: pd.DataFrame, medians: dict) -> pd.DataFrame:
    df_out = df.copy()
    for col in CANONICAL_FEATURES:
        if col in PHYSIOLOGICAL_COLS:
            df_out.loc[df_out[col] == 0, col] = np.nan
        df_out[col] = df_out[col].fillna(medians[col])
    return df_out


def train_diacare_model(
    raw_data_path: str = "diacare_ml/data/raw/diabetes_raw.csv",
    processed_data_path: str = "diacare_ml/data/processed/diabetes_processed.csv",
    model_output_dir: str = "diacare_ml/model",
) -> dict:
    """
    Execute leak-free split -> train-only imputation -> clinical-bound scaling ->
    5-fold CV + Random Forest training -> artifact export.
    """
    df_raw = pd.read_csv(raw_data_path)
    raw_inspection = inspect_dataset(df_raw)
    duplicates_info = check_duplicates(df_raw)
    iqr_report = examine_iqr_outliers(df_raw)

    # Step 1: Split BEFORE any imputation or scaling to eliminate test-set data leakage
    train_df_raw, test_df_raw = train_test_split(
        df_raw,
        test_size=0.20,
        random_state=42,
        stratify=df_raw[TARGET_COLUMN],
    )

    # Step 2: Fit medians strictly on training split, apply to train & test independently
    train_medians = _fit_train_medians(train_df_raw)
    train_df_clean = _apply_imputation(train_df_raw, train_medians)
    test_df_clean = _apply_imputation(test_df_raw, train_medians)

    # Step 3: Scale with fixed clinical reference bounds (DEFAULT_BOUNDS)
    scaler = DiaCareMinMaxScaler(feature_bounds=DEFAULT_BOUNDS)
    train_df_norm = scaler.transform(train_df_clean, feature_cols=CANONICAL_FEATURES)
    test_df_norm = scaler.transform(test_df_clean, feature_cols=CANONICAL_FEATURES)

    # Export processed dataset (with clinical CDRI computed on raw clean values for analysis)
    full_clean = _apply_imputation(df_raw, train_medians)
    df_processed = add_cdri_to_dataframe(full_clean)
    if processed_data_path:
        parent = os.path.dirname(processed_data_path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        df_processed.to_csv(processed_data_path, index=False)

    X_train = train_df_norm[FEATURE_COLUMNS]
    y_train = train_df_norm[TARGET_COLUMN]
    X_test = test_df_norm[FEATURE_COLUMNS]
    y_test = test_df_norm[TARGET_COLUMN]

    rf_params = {
        "n_estimators": 150,
        "max_depth": 10,
        "min_samples_split": 4,
        "min_samples_leaf": 2,
        "class_weight": "balanced",
        "random_state": 42,
    }

    # Step 4: 5-fold stratified cross-validation on training split
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    cv_scores = cross_val_score(
        RandomForestClassifier(**rf_params), X_train, y_train, cv=cv, scoring="f1_macro"
    )

    rf_model = RandomForestClassifier(**rf_params)
    rf_model.fit(X_train, y_train)

    os.makedirs(model_output_dir, exist_ok=True)
    model_filepath = os.path.join(model_output_dir, "random_forest.joblib")
    scaler_filepath = os.path.join(model_output_dir, "scaler.joblib")
    config_filepath = os.path.join(model_output_dir, "feature_config.json")

    joblib.dump(rf_model, model_filepath)
    scaler.save(scaler_filepath)

    feature_config = {
        "canonical_features": CANONICAL_FEATURES,
        "all_input_features": FEATURE_COLUMNS,
        "target_classes": list(rf_model.classes_),
        "hyperparameters": rf_params,
        "feature_bounds": scaler.bounds,
        "train_medians": train_medians,
        "cv_f1_macro_mean": round(float(cv_scores.mean()), 4),
        "cv_f1_macro_std": round(float(cv_scores.std()), 4),
        "dataset_note": "Trained on clinically modeled synthetic cohort (advisory only).",
    }

    with open(config_filepath, "w", encoding="utf-8") as f:
        json.dump(feature_config, f, indent=2)

    return {
        "rf_model": rf_model,
        "scaler": scaler,
        "X_train": X_train,
        "X_test": X_test,
        "y_train": y_train,
        "y_test": y_test,
        "feature_config": feature_config,
        "raw_inspection": raw_inspection,
        "duplicates_info": duplicates_info,
        "iqr_report": iqr_report,
    }


if __name__ == "__main__":
    res = train_diacare_model()
    print(
        f"Training complete. Train={len(res['X_train'])}, Test={len(res['X_test'])}, "
        f"5-Fold CV Macro-F1={res['feature_config']['cv_f1_macro_mean']:.4f}"
    )
