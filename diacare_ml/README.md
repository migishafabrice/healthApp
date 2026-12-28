# DiaCare Clinical Scoring, Advisory ML & Decision Support System

This module implements the deterministic ADA/WHO clinical scoring engine, advisory Random Forest classifier, and rule-based decision-support component for **DiaCare**, a mobile Type 2 Diabetes self-management application.

---

## 1. Architecture Overview

```
[ Patient Monitoring Data ]
            │
            ▼
   [ Unified Clinical CDRI Engine ]  (Primary & Authoritative: ADA/WHO U-shaped sub-risks,
            │                         Control Score 0–100, CDRI 0.0–1.0, Red-Flag Overrides)
            ▼
   [ Advisory Random Forest Model ]  (Leak-free split-before-fit scaler/imputer, 8 raw features,
            │                         clearly labeled advisory_ml_risk_level + probabilities)
            ▼
 [ Clinical Decision Support Engine ] (Complete non-overlapping ADA/WHO guidance & urgent alerts)
            │
            ▼
   [ FastAPI REST Endpoint ]         (POST /predict-risk with Pydantic range validation & API key)
```

---

## 2. Primary Deterministic Clinical Scoring (CDRI & Control Score)

The clinical engine (`diacare_ml/cdri/cdri_calculator.py`) enforces a single monotonic scale:
- **CDRI Risk Index:** `0.0` (lowest risk) to `1.0` (highest risk)
- **Control Score:** `0` to `100` (`round((1 - CDRI) * 100)`, higher = better control)

| Indicator | Weight | Clinical Target (ADA / WHO) | U-Shaped Safety Alerts |
| :--- | :---: | :--- | :--- |
| Blood Glucose (Fasting / Post-Meal) | 26% | Fasting `80–130 mg/dL`; Post-meal `< 180 mg/dL` | `< 70` (Level 1 Hypo), `< 54` (Level 2 Hypo), `>= 300 mg/dL` |
| HbA1c | 20% | `< 7.0%` | `>= 10.0%` urgent clinical review |
| Blood Pressure (Sys / Dia) | 14% | `< 130/80 mmHg` and `>= 90/60 mmHg` | `< 90/60` (Hypotension), `>= 180/120` (Crisis) |
| Medication Adherence | 14% | `>= 85%` (re-weighted out when 0 active Rx) | — |
| Physical Activity | 9% | WHO `150 min/week` scaled to date window | — |
| Dietary Behaviour | 7% | Logging consistency (50%) + Portion balance (50%) | — |
| BMI | 5% | WHO `18.5–24.9 kg/m²` | `< 16.0` Severe Underweight |
| Reported Symptoms | 5% | `0.0–10.0` severity-weighted burden | Severity `5/5` or burden `>= 8.0/10` |

Missing indicators are dynamically re-weighted across available metrics. If no core vital sign (glucose, HbA1c, or BP) is present, the engine returns `insufficient_data = true` instead of a synthetic `100/100`. Any clinical red flag caps `control_score <= 30` and sets `risk_level = "High"`.

---

## 3. Advisory ML Pipeline (Synthetic Cohort Disclosure)

> **Important:** The Random Forest model is trained on **1,200 clinically modeled synthetic patient records** (`diacare_ml/data/generate_dataset.py`) covering optimal, mixed-risk, hypoglycemic, hypotensive, and severe-hyperglycemic profiles. It is surfaced strictly as an **advisory** risk estimate alongside the authoritative deterministic clinical score.

### Leak-Free Preprocessing & Training
1. Stratified 80/20 train/test split (`960` train, `240` test) performed **before** median imputation and fixed-clinical-bound scaling.
2. Uses only the 8 independent monitoring variables (`cdri_score` is excluded from model features to prevent circular collinearity).
3. Evaluated with 5-fold stratified cross-validation and held-out test metrics (no hardcoded fallback metrics).

### Held-Out Synthetic Cohort Metrics (`240` Test Records)
- **5-Fold CV Macro-F1:** `0.919 ± 0.009`
- **Test Accuracy:** `93.33%`
- **Test Macro Precision / Recall / F1:** `93.88%` / `93.40%` / `93.47%`
- **Test ROC-AUC (OvR Macro):** `0.9885`

---

## 4. Execution & Reproduction

```bash
python diacare_ml/data/generate_dataset.py
python diacare_ml/model/train.py
python diacare_ml/model/evaluate.py
python -m pytest diacare_ml/tests/test_pipeline.py -v
```
