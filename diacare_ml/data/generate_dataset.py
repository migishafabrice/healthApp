"""
Clinically Modeled Synthetic Dataset Generator for DiaCare Advisory ML Module.

NOTE: This generates a deterministic, clinically grounded *synthetic* cohort
including mixed real-world Type 2 Diabetes profiles (e.g., high glucose with
normal BMI, hypertension-dominant profiles, hypoglycemia, and boundary noise)
for research & advisory ML modeling. It is NOT derived from real patient PHI.
"""

import os

import numpy as np
import pandas as pd

from diacare_ml.cdri.cdri_calculator import evaluate_clinical_cdri


def generate_diacare_dataset(
    output_raw_path: str = "diacare_ml/data/raw/diabetes_raw.csv",
    n_samples: int = 1200,
    seed: int = 42,
) -> pd.DataFrame:
    """
    Generate a diverse, mixed-profile synthetic T2D monitoring cohort labeled
    via clinically grounded ADA/WHO risk assessment plus realistic clinical variance.
    """
    rng = np.random.default_rng(seed)

    # Sample diverse, partially independent physiological & behavioral distributions
    # so the model encounters realistic mixed profiles (not 3 linearly separable blobs).
    archetype = rng.choice(
        ["controlled", "glycemic_only", "mixed_moderate", "uncontrolled", "hypo_risk"],
        size=n_samples,
        p=[0.28, 0.18, 0.28, 0.20, 0.06],
    )

    rows = []
    for kind in archetype:
        if kind == "controlled":
            g = rng.normal(105, 16)
            h = rng.normal(6.2, 0.5)
            bp = rng.normal(118, 10)
            bmi = rng.normal(24.5, 3.2)
            mas = rng.beta(8, 2)
            dcs = rng.beta(7, 2.5)
            ecs = rng.beta(6, 3)
            sss = rng.gamma(1.2, 0.8)
        elif kind == "glycemic_only":
            # Mixed real-world profile: poor glycemic control despite decent BMI/activity
            g = rng.normal(185, 35)
            h = rng.normal(8.4, 0.9)
            bp = rng.normal(124, 12)
            bmi = rng.normal(25.0, 3.5)
            mas = rng.beta(5, 3)
            dcs = rng.beta(5, 3)
            ecs = rng.beta(6, 3)
            sss = rng.gamma(2.0, 1.2)
        elif kind == "mixed_moderate":
            g = rng.normal(142, 26)
            h = rng.normal(7.4, 0.8)
            bp = rng.normal(136, 13)
            bmi = rng.normal(29.0, 4.0)
            mas = rng.beta(4.5, 3.5)
            dcs = rng.beta(4, 3.5)
            ecs = rng.beta(3.5, 4)
            sss = rng.gamma(2.5, 1.3)
        elif kind == "uncontrolled":
            g = rng.normal(220, 45)
            h = rng.normal(9.6, 1.3)
            bp = rng.normal(154, 18)
            bmi = rng.normal(33.5, 4.8)
            mas = rng.beta(2.2, 5.5)
            dcs = rng.beta(2.2, 5.0)
            ecs = rng.beta(2.0, 5.5)
            sss = rng.normal(6.8, 1.8)
        else:  # hypo_risk
            g = rng.normal(60, 9)
            h = rng.normal(6.5, 0.9)
            bp = rng.normal(116, 14)
            bmi = rng.normal(24.0, 4.0)
            mas = rng.beta(5, 3)
            dcs = rng.beta(4, 4)
            ecs = rng.beta(4, 4)
            sss = rng.normal(5.2, 2.0)

        g = float(np.clip(g, 42.0, 340.0))
        h = float(np.clip(h, 4.3, 14.0))
        bp = float(np.clip(bp, 75.0, 200.0))
        bmi = float(np.clip(bmi, 15.5, 48.0))
        mas = float(np.clip(mas, 0.0, 1.0))
        dcs = float(np.clip(dcs, 0.0, 1.0))
        ecs = float(np.clip(ecs, 0.0, 1.0))
        sss = float(np.clip(sss, 0.0, 10.0))

        # Ground-truth clinical assessment + small boundary noise (~5%) for realistic calibration
        clinical = evaluate_clinical_cdri(
            fasting_glucose=g,
            hba1c=h,
            systolic_bp=bp,
            bmi=bmi,
            medication_adherence=mas,
            dietary_behaviour=dcs,
            physical_activity=ecs,
            reported_symptoms=sss,
        )
        cdri_noisy = float(np.clip(clinical["cdri_score"] + rng.normal(0.0, 0.035), 0.0, 1.0))
        if clinical["red_flags"]:
            label = "High"
        elif cdri_noisy < 0.30:
            label = "Low"
        elif cdri_noisy < 0.55:
            label = "Moderate"
        else:
            label = "High"

        rows.append(
            {
                "fasting_blood_glucose": round(g, 1),
                "hba1c": round(h, 2),
                "medication_adherence": round(mas, 2),
                "dietary_behaviour": round(dcs, 2),
                "physical_activity": round(ecs, 2),
                "blood_pressure": round(bp, 1),
                "bmi": round(bmi, 1),
                "reported_symptoms": round(sss, 1),
                "risk_level": label,
            }
        )

    df = pd.DataFrame(rows).sample(frac=1.0, random_state=seed).reset_index(drop=True)

    if output_raw_path:
        parent = os.path.dirname(output_raw_path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        df.to_csv(output_raw_path, index=False)
        print(f"Dataset generated with {len(df)} records saved to {output_raw_path}")
    return df


if __name__ == "__main__":
    generate_diacare_dataset()
