"""
DiaCare Rule-Based Clinical Decision Support Engine.
Aligned with ADA Standards of Care (Fasting 80-130 mg/dL, Post-meal <180 mg/dL,
HbA1c <7.0%, BP <130/80 mmHg) and WHO BMI & Physical Activity guidelines.
"""

from typing import Any, Dict, List


def generate_recommendations(prediction_output: Dict[str, Any]) -> Dict[str, Any]:
    """
    Generate consistent clinical explanations, red-flag alerts, and rule-based
    self-management recommendations covering all 8 physiological & behavioral domains.
    """
    risk_level = prediction_output.get("risk_level", "Moderate")
    cdri_score = prediction_output.get("cdri_score", 0.5)
    control_score = prediction_output.get("control_score")
    summary = prediction_output.get("patient_monitoring_summary", {})
    probs = prediction_output.get("probabilities", {})
    red_flags: List[str] = list(prediction_output.get("red_flags", []))

    glucose = summary.get("fasting_blood_glucose")
    hba1c = summary.get("hba1c")
    med_adherence = summary.get("medication_adherence")  # None = not on Rx
    diet_compliance = summary.get("dietary_behaviour")
    exercise_compliance = summary.get("physical_activity")
    bp = summary.get("blood_pressure")
    diastolic = summary.get("diastolic_bp")
    bmi = summary.get("bmi")
    symptoms = summary.get("reported_symptoms")

    recommendations: List[Dict[str, str]] = []
    explanations: List[str] = []

    # --- 1. Clinical Explanations (Complete, Non-Overlapping Partitions) ---
    if glucose is not None:
        if glucose < 54.0:
            msg = f"Fasting blood glucose is critically low at {glucose:.0f} mg/dL (Level 2 Hypoglycemia < 54 mg/dL)."
            explanations.append(msg)
            if not any("hypoglycemia" in f.lower() for f in red_flags):
                red_flags.append(msg)
            recommendations.append(
                {
                    "category": "Hypoglycemia Safety",
                    "priority": "Urgent",
                    "action": "Treat low blood sugar immediately (15g fast-acting carbohydrates, recheck in 15 minutes) and seek prompt medical advice if symptoms persist or worsen.",
                    "rationale": "Blood glucose below 54 mg/dL carries acute neuroglycopenic risk per ADA hypoglycemia guidelines.",
                }
            )
        elif glucose < 70.0:
            msg = f"Fasting blood glucose is low at {glucose:.0f} mg/dL (Hypoglycemia < 70 mg/dL; ADA Target: 80–130 mg/dL)."
            explanations.append(msg)
            if not any("hypoglycemia" in f.lower() for f in red_flags):
                red_flags.append(msg)
            recommendations.append(
                {
                    "category": "Hypoglycemia Safety",
                    "priority": "High",
                    "action": "Follow the 15-15 rule (15g quick carbohydrates, recheck after 15 minutes) and discuss recurring low readings with your clinician.",
                    "rationale": "Blood glucose under 70 mg/dL requires prompt attention to prevent severe hypoglycemia.",
                }
            )
        elif glucose < 80.0:
            explanations.append(
                f"Fasting blood glucose ({glucose:.0f} mg/dL) is slightly below the ADA fasting target (80–130 mg/dL); watch for low-sugar symptoms."
            )
        elif glucose <= 130.0:
            explanations.append(
                f"Fasting blood glucose ({glucose:.0f} mg/dL) is within the ADA T2D target range (80–130 mg/dL)."
            )
        elif glucose <= 180.0:
            explanations.append(
                f"Fasting blood glucose ({glucose:.0f} mg/dL) is moderately above the ADA target (80–130 mg/dL)."
            )
        elif glucose < 300.0:
            explanations.append(
                f"Fasting blood glucose is markedly elevated at {glucose:.0f} mg/dL (ADA Target: 80–130 mg/dL)."
            )
        else:
            msg = f"Fasting blood glucose is critically high at {glucose:.0f} mg/dL (>= 300 mg/dL)."
            explanations.append(msg)
            if not any("hyperglycemia" in f.lower() for f in red_flags):
                red_flags.append(msg)
            recommendations.append(
                {
                    "category": "Hyperglycemia Safety",
                    "priority": "Urgent",
                    "action": "Hydrate with water, recheck blood glucose, check for ketones if advised by your care team, and contact a clinician urgently.",
                    "rationale": "Sustained glucose >= 300 mg/dL increases acute dehydration and hyperglycemic crisis risk.",
                }
            )

    if hba1c is not None:
        if hba1c < 7.0:
            explanations.append(
                f"HbA1c ({hba1c:.1f}%) meets the ADA glycemic control target (< 7.0%)."
            )
        elif hba1c < 8.0:
            explanations.append(
                f"HbA1c ({hba1c:.1f}%) is moderately above target (ADA Target: < 7.0%)."
            )
        else:
            explanations.append(
                f"HbA1c ({hba1c:.1f}%) is significantly above target (ADA Target: < 7.0%), increasing complication risk."
            )

    if bp is not None:
        bp_label = f"{bp:.0f}/{diastolic:.0f}" if diastolic is not None else f"{bp:.0f}"
        if bp < 90.0 or (diastolic is not None and diastolic < 60.0):
            explanations.append(
                f"Blood pressure ({bp_label} mmHg) is below normal (< 90/60 mmHg; hypotension risk)."
            )
            recommendations.append(
                {
                    "category": "Blood Pressure Safety",
                    "priority": "High",
                    "action": "Re-check blood pressure while seated, hydrate, and consult a clinician if you feel dizzy, faint, or unwell.",
                    "rationale": "Low blood pressure can cause dizziness or falls and may require medication review.",
                }
            )
        elif bp >= 180.0 or (diastolic is not None and diastolic >= 120.0):
            msg = f"Blood pressure is severely elevated at {bp_label} mmHg (>= 180/120 mmHg)."
            explanations.append(msg)
            if not any("hypertensive" in f.lower() for f in red_flags):
                red_flags.append(msg)
            recommendations.append(
                {
                    "category": "Blood Pressure Safety",
                    "priority": "Urgent",
                    "action": "Rest for 5 minutes and re-measure. Seek urgent medical care, especially if experiencing chest pain, shortness of breath, or vision changes.",
                    "rationale": "Readings >= 180/120 mmHg indicate potential hypertensive crisis.",
                }
            )
        elif bp >= 140.0 or (diastolic is not None and diastolic >= 90.0):
            explanations.append(
                f"Blood pressure ({bp_label} mmHg) is high (ADA/ACC T2D Target: < 130/80 mmHg)."
            )
            recommendations.append(
                {
                    "category": "Blood Pressure Management",
                    "priority": "High",
                    "action": "Limit dietary sodium, monitor BP daily at rest, and review persistent readings >= 140/90 mmHg with your clinician.",
                    "rationale": "Controlling blood pressure reduces cardiovascular, kidney, and retinal complications in T2D.",
                }
            )
        elif bp >= 130.0 or (diastolic is not None and diastolic >= 80.0):
            explanations.append(
                f"Blood pressure ({bp_label} mmHg) is mildly elevated above the T2D target (< 130/80 mmHg)."
            )
        else:
            explanations.append(
                f"Blood pressure ({bp_label} mmHg) is within the ADA/ACC T2D target (< 130/80 mmHg)."
            )

    if bmi is not None:
        if bmi < 18.5:
            explanations.append(
                f"BMI ({bmi:.1f} kg/m²) is in the Underweight range (WHO Normal: 18.5–24.9 kg/m²)."
            )
            recommendations.append(
                {
                    "category": "Weight & Nutrition",
                    "priority": "Medium",
                    "action": "Discuss unintentional weight loss or low BMI with your clinician or dietitian to ensure adequate nutrition.",
                    "rationale": "Underweight status in T2D can reflect inadequate caloric intake or poorly controlled hyperglycemia.",
                }
            )
        elif bmi < 25.0:
            explanations.append(
                f"BMI ({bmi:.1f} kg/m²) is within the WHO healthy range (18.5–24.9 kg/m²)."
            )
        elif bmi < 30.0:
            explanations.append(
                f"BMI ({bmi:.1f} kg/m²) is in the Overweight range (WHO Healthy: 18.5–24.9 kg/m²)."
            )
            recommendations.append(
                {
                    "category": "Weight Management",
                    "priority": "Medium",
                    "action": "Target gradual, sustainable weight management (5–7% reduction) through balanced portions and regular aerobic/resistance activity.",
                    "rationale": "Modest weight loss significantly improves insulin sensitivity and fasting glucose.",
                }
            )
        else:
            explanations.append(
                f"BMI ({bmi:.1f} kg/m²) is in the Obese range (>= 30 kg/m²)."
            )
            recommendations.append(
                {
                    "category": "Weight Management",
                    "priority": "High",
                    "action": "Work with your healthcare team or dietitian on a structured nutrition and physical activity plan for gradual weight reduction.",
                    "rationale": "Reducing excess adiposity lowers insulin resistance, HbA1c, and cardiovascular risk.",
                }
            )

    if symptoms is not None and symptoms > 0.0:
        if symptoms >= 6.0:
            explanations.append(
                f"Significant symptom burden reported ({symptoms:.1f}/10), warranting clinical attention."
            )
            recommendations.append(
                {
                    "category": "Symptom Follow-Up",
                    "priority": "High",
                    "action": "Discuss your severe or recurring symptoms with a healthcare provider promptly, especially blurred vision, numbness, dizziness, or chest discomfort.",
                    "rationale": "Persistent or high-severity symptoms may indicate acute glycemic swings or emerging complications.",
                }
            )
        elif symptoms >= 3.0:
            explanations.append(
                f"Moderate symptom burden reported ({symptoms:.1f}/10); track triggers alongside glucose and meals."
            )
            recommendations.append(
                {
                    "category": "Symptom Tracking",
                    "priority": "Medium",
                    "action": "Continue logging symptom timing alongside blood glucose and meals, and share recurring patterns with your clinician.",
                    "rationale": "Correlating symptoms with vitals helps identify modifiable lifestyle or therapy triggers.",
                }
            )

    # --- 2. Overall Risk-Level & Behavioral Recommendations ---
    if risk_level == "High":
        recommendations.append(
            {
                "category": "Clinical Consultation",
                "priority": "High",
                "action": "Schedule a clinical consultation with your healthcare provider to review your diabetes management plan.",
                "rationale": "High composite risk reflects out-of-target vitals or clinical safety flags requiring professional evaluation.",
            }
        )
    elif risk_level == "Moderate":
        recommendations.append(
            {
                "category": "Self-Monitoring",
                "priority": "Medium",
                "action": "Maintain regular blood glucose and blood pressure logging and keep main meals to moderate, balanced portions.",
                "rationale": "Moderate risk indicates opportunities to tighten glycemic and lifestyle consistency.",
            }
        )
    else:
        recommendations.append(
            {
                "category": "Maintenance",
                "priority": "Low",
                "action": "Continue your daily self-management routine (ADA Targets: Fasting 80–130 mg/dL, HbA1c < 7.0%, BP < 130/80 mmHg).",
                "rationale": "Low complication risk reflects well-controlled vitals and consistent habits.",
            }
        )

    if med_adherence is not None and med_adherence < 0.80:
        vitals_elevated = (glucose is not None and glucose > 130.0) or (
            bp is not None and bp >= 130.0
        )
        recommendations.append(
            {
                "category": "Medication Adherence",
                "priority": "High" if (med_adherence < 0.50 or vitals_elevated) else "Medium",
                "action": "Use daily reminders or pill organizers to stay consistent with your prescribed medications, and consult your clinician before making any dose changes.",
                "rationale": f"Logged medication adherence is {round(med_adherence * 100)}%; consistent therapy is key to stable glycemic control.",
            }
        )

    if exercise_compliance is not None and exercise_compliance < 0.70:
        recommendations.append(
            {
                "category": "Physical Activity",
                "priority": "Medium",
                "action": "Build toward at least 150 minutes per week of moderate aerobic activity (brisk walking, cycling) spread across 3+ days per WHO/ADA guidelines.",
                "rationale": "Regular moderate exercise improves insulin sensitivity, lowers HbA1c, and supports healthy blood pressure.",
            }
        )

    if diet_compliance is not None and diet_compliance < 0.70:
        recommendations.append(
            {
                "category": "Dietary Management",
                "priority": "Medium",
                "action": "Log meals consistently, prioritize high-fiber vegetables and lean protein, and favor Light or Moderate portions over Heavy portions.",
                "rationale": "Balanced portions and regular meal tracking reduce post-meal blood glucose spikes.",
            }
        )

    return {
        "cdri_score": cdri_score,
        "control_score": control_score,
        "risk_level": risk_level,
        "red_flags": red_flags,
        "prediction_confidence": probs.get(risk_level, 0.0),
        "explanations": explanations,
        "recommendations": recommendations,
    }
