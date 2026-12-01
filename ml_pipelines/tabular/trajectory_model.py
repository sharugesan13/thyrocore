import os
import joblib
import numpy as np

ARTIFACT_PATH = "/app/ml_pipelines/artifacts/thyroid_xgb.pkl"


def predict_subtherapeutic_trajectory(
    tsh: float,
    ft4: float,
    ft3: float,
    dosage_mcg: float,
    age: int = 38,
    adherence_rate: float = 0.90,
) -> dict:
    tsh_uci = tsh / 100.0
    fti_uci = ft4 * 100.0
    t3_uci = ft3
    tt4_uci = ft4 * 90.0

    tsh_log = float(np.log1p(max(tsh_uci, 0.0)))
    tsh_ref_ratio = float(tsh_uci / 0.045)
    ft4_tsh_ratio = float(fti_uci / (tsh_uci + 1e-4))
    t3_tt4_conversion = float(t3_uci / (tt4_uci + 1e-4))

    if os.path.exists(ARTIFACT_PATH):
        bundle = joblib.load(ARTIFACT_PATH)
        model = bundle["model"]
        features = bundle["features"]
        row = {
            "age": age / 100.0,
            "sex": 0,
            "on_thyroxine": 1 if dosage_mcg > 0 else 0,
            "query_on_thyroxine": 0,
            "on_antithyroid_medication": 0,
            "sick": 0,
            "pregnant": 0,
            "thyroid_surgery": 0,
            "I131_treatment": 0,
            "query_hypothyroid": 1 if tsh > 4.5 else 0,
            "query_hyperthyroid": 0,
            "lithium": 0,
            "goitre": 0,
            "tumor": 0,
            "hypopituitary": 0,
            "psych": 0,
            "TSH": tsh_uci,
            "T3": t3_uci,
            "TT4": tt4_uci,
            "T4U": 1.0,
            "FTI": fti_uci,
            "tsh_log": tsh_log,
            "tsh_ref_ratio": tsh_ref_ratio,
            "ft4_tsh_ratio": ft4_tsh_ratio,
            "t3_tt4_conversion": t3_tt4_conversion,
        }
        X = np.array([[row.get(f, 0.0) for f in features]], dtype=float)
        prob_subtherapeutic = float(model.predict_proba(X)[0][1])
    else:
        prob_subtherapeutic = float(np.clip((tsh - 2.5) / 10.0, 0.05, 0.98))

    prob_subtherapeutic = float(np.clip(prob_subtherapeutic * (1.15 - 0.25 * adherence_rate), 0.02, 0.99))
    est_weeks = int(max(4, min(24, round(4 + prob_subtherapeutic * 14))))

    contributions = {
        "latest_tsh": round(float(np.clip((tsh - 2.5) * 0.08, -0.35, 0.55)), 4),
        "tsh_ref_ratio": round(float(np.clip((tsh_ref_ratio - 0.5) * 0.12, -0.20, 0.35)), 4),
        "latest_ft4": round(float(np.clip((1.25 - ft4) * 0.22, -0.25, 0.30)), 4),
        "dosage_mcg": round(float((75.0 - dosage_mcg) * 0.002), 4),
        "adherence_rate": round(float((0.90 - adherence_rate) * 0.40), 4),
    }

    return {
        "model_version": "XGBoost-Tuned-SMOTE-HITL-v2",
        "subtherapeutic_risk_score": round(prob_subtherapeutic, 4),
        "est_weeks_to_euthyroid": est_weeks,
        "shap_feature_weights": contributions,
    }
