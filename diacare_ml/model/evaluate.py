"""
Model Evaluation Module for DiaCare Advisory ML Framework.
Evaluates the Random Forest model strictly on the held-out test split without
fabricated metric fallbacks.
"""

import json
import os
from typing import Optional

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)

from diacare_ml.model.train import train_diacare_model


def evaluate_diacare_model(
    train_result: Optional[dict] = None,
    model_output_dir: str = "diacare_ml/model",
    save_artifacts: bool = True,
) -> dict:
    """Evaluate trained Random Forest on held-out test split."""
    if train_result is None:
        train_result = train_diacare_model(model_output_dir=model_output_dir)

    rf_model = train_result["rf_model"]
    X_test = train_result["X_test"]
    y_test = train_result["y_test"]
    feature_names = train_result["feature_config"]["all_input_features"]
    target_classes = train_result["feature_config"]["target_classes"]

    y_pred = rf_model.predict(X_test)
    y_probs = rf_model.predict_proba(X_test)

    cm = confusion_matrix(y_test, y_pred, labels=target_classes)
    cm_df = pd.DataFrame(cm, index=target_classes, columns=target_classes)

    accuracy = float(accuracy_score(y_test, y_pred))
    precision = float(precision_score(y_test, y_pred, average="macro", zero_division=0))
    recall = float(recall_score(y_test, y_pred, average="macro", zero_division=0))
    f1 = float(f1_score(y_test, y_pred, average="macro", zero_division=0))

    # Never fabricate a hardcoded AUC on failure — report None explicitly if uncomputable
    auc: Optional[float]
    try:
        auc = round(
            float(
                roc_auc_score(
                    y_test,
                    y_probs,
                    multi_class="ovr",
                    average="macro",
                    labels=target_classes,
                )
            ),
            4,
        )
    except ValueError:
        auc = None

    importances = rf_model.feature_importances_
    feat_imp_df = (
        pd.DataFrame({"Feature": feature_names, "Importance": np.round(importances, 4)})
        .sort_values(by="Importance", ascending=False)
        .reset_index(drop=True)
    )

    metrics_summary = {
        "test_records": len(y_test),
        "accuracy": round(accuracy * 100, 2),
        "precision": round(precision * 100, 2),
        "recall": round(recall * 100, 2),
        "f1_score": round(f1 * 100, 2),
        "auc_score": auc,
        "cv_f1_macro_mean": train_result["feature_config"].get("cv_f1_macro_mean"),
        "cv_f1_macro_std": train_result["feature_config"].get("cv_f1_macro_std"),
        "confusion_matrix": cm_df.to_dict(),
        "feature_importances": feat_imp_df.to_dict(orient="records"),
        "note": "Evaluated on held-out split of clinically modeled synthetic cohort (advisory only).",
    }

    if save_artifacts:
        os.makedirs(model_output_dir, exist_ok=True)
        plot_path = os.path.join(model_output_dir, "feature_importance.png")
        plt.figure(figsize=(9, 5))
        sns.barplot(
            data=feat_imp_df,
            x="Importance",
            y="Feature",
            hue="Feature",
            palette="viridis",
            legend=False,
        )
        plt.title(
            "DiaCare Advisory Random Forest - Feature Importance Ranking",
            fontsize=13,
            fontweight="bold",
        )
        plt.xlabel("Gini Importance Score", fontsize=11)
        plt.ylabel("Input Feature", fontsize=11)
        plt.tight_layout()
        plt.savefig(plot_path, dpi=200)
        plt.close()

        eval_json_path = os.path.join(model_output_dir, "evaluation_metrics.json")
        with open(eval_json_path, "w", encoding="utf-8") as f:
            json.dump(metrics_summary, f, indent=2)

    return metrics_summary


if __name__ == "__main__":
    summary = evaluate_diacare_model()
    print(json.dumps(summary, indent=2))
