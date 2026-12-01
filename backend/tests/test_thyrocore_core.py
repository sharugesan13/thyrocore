from app.services.ocr_pipeline import parse_thyroid_biomarkers
from ml_pipelines.tabular.trajectory_model import predict_subtherapeutic_trajectory


def test_ocr_biomarker_extraction_and_flags():
    sample_report = """
    DIAGNOSTIC ENDOCRINE LABORATORY REPORT
    Collection Date: 2026-10-15
    Thyroid Stimulating Hormone (TSH): 7.42 mIU/L (Ref: 0.45 - 4.50)
    Free T4 (FT4): 0.81 ng/dL (Ref: 0.82 - 1.77)
    Free T3 (FT3): 2.45 pg/mL (Ref: 2.00 - 4.40)
    Anti-TPO: 185.0 IU/mL (Ref: 0.0 - 34.0)
    """
    parsed = parse_thyroid_biomarkers(sample_report)
    assert parsed["detected_date"] == "2026-10-15"

    by_name = {item["name"]: item for item in parsed["biomarkers"]}
    assert by_name["TSH"]["value"] == 7.42
    assert by_name["TSH"]["flag"] == "HIGH"
    assert by_name["Free T4"]["value"] == 0.81
    assert by_name["Free T4"]["flag"] == "LOW"
    assert by_name["Free T3"]["flag"] == "NORMAL"
    assert by_name["Anti-TPO"]["flag"] == "HIGH"


def test_xgboost_subtherapeutic_risk_stratification():
    high_risk = predict_subtherapeutic_trajectory(
        tsh=14.8, ft4=0.72, ft3=2.1, dosage_mcg=50.0, age=34, adherence_rate=0.95
    )
    low_risk = predict_subtherapeutic_trajectory(
        tsh=1.6, ft4=1.32, ft3=3.3, dosage_mcg=100.0, age=34, adherence_rate=0.98
    )

    assert 0.0 <= high_risk["subtherapeutic_risk_score"] <= 1.0
    assert high_risk["subtherapeutic_risk_score"] > low_risk["subtherapeutic_risk_score"]
    assert "latest_tsh" in high_risk["shap_feature_weights"]
