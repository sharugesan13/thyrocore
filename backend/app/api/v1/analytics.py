import uuid
from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_clinician
from app.core.database import get_db
from app.models.entities import (
    ClinicianProfile,
    LabResult,
    MedicationProtocol,
    MLTrajectoryForecast,
    PatientProfile,
)
from ml_pipelines.tabular.trajectory_model import predict_subtherapeutic_trajectory

router = APIRouter(prefix="/analytics", tags=["Multimodal Clinical AI"])


@router.post("/patients/{patient_id}/forecast")
async def run_biomarker_trajectory_forecast(
    patient_id: uuid.UUID,
    clinician: ClinicianProfile = Depends(get_current_clinician),
    db: AsyncSession = Depends(get_db),
):
    patient = (
        await db.execute(select(PatientProfile).where(PatientProfile.id == patient_id))
    ).scalar_one_or_none()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")

    latest_lab = (
        await db.execute(
            select(LabResult)
            .where(LabResult.patient_id == patient.id, LabResult.hitl_verified.is_(True))
            .order_by(desc(LabResult.test_date))
            .limit(1)
        )
    ).scalar_one_or_none()
    if not latest_lab or latest_lab.tsh_miu_l is None:
        raise HTTPException(
            status_code=400,
            detail="At least one HITL-verified TSH result is required before running ML forecast.",
        )

    active_proto = (
        await db.execute(
            select(MedicationProtocol)
            .where(
                MedicationProtocol.patient_id == patient.id,
                MedicationProtocol.is_active.is_(True),
            )
            .order_by(desc(MedicationProtocol.started_at))
            .limit(1)
        )
    ).scalar_one_or_none()

    prediction = predict_subtherapeutic_trajectory(
        tsh=float(latest_lab.tsh_miu_l),
        ft4=float(latest_lab.ft4_ng_dl or 1.05),
        ft3=float(latest_lab.ft3_pg_ml or 2.85),
        dosage_mcg=float(active_proto.dosage_mcg if active_proto else 50.0),
    )

    forecast_record = MLTrajectoryForecast(
        patient_id=patient.id,
        model_version=prediction["model_version"],
        subtherapeutic_risk_score=Decimal(str(prediction["subtherapeutic_risk_score"])),
        est_weeks_to_euthyroid=prediction["est_weeks_to_euthyroid"],
        shap_feature_weights=prediction["shap_feature_weights"],
    )
    db.add(forecast_record)
    await db.commit()
    await db.refresh(forecast_record)

    return {
        "forecast_id": str(forecast_record.id),
        "patient_id": str(patient.id),
        **prediction,
    }
