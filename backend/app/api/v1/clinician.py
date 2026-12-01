import uuid
from datetime import datetime, timezone
from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import case, desc, select
from sqlalchemy.ext.asyncio import AsyncSession
from weasyprint import HTML

from app.api.deps import get_current_clinician
from app.core.database import get_db
from app.models.entities import (
    ClinicianProfile,
    LabResult,
    MedicationProtocol,
    MLTrajectoryForecast,
    PatientClinicianCare,
    PatientProfile,
    SymptomLog,
    TitrationEvent,
    UltrasoundPrediction,
    UltrasoundStudy,
    User,
)
from app.schemas.clinician import (
    LongitudinalDataPoint,
    PatientTimelineResponse,
    SymptomTrendPoint,
    TitrationPinCreate,
    TitrationPinResponse,
    TriagePatientSummary,
)

router = APIRouter(prefix="/clinician", tags=["Endocrinologist Workstation"])


@router.get("/triage-queue", response_model=list[TriagePatientSummary])
async def get_cohort_triage_queue(
    clinician: ClinicianProfile = Depends(get_current_clinician),
    db: AsyncSession = Depends(get_db),
):
    priority_order = case(
        (PatientProfile.triage_status == "CRITICAL", 1),
        (PatientProfile.triage_status == "MONITOR", 2),
        else_=3,
    )

    stmt = (
        select(PatientProfile, User)
        .join(User, PatientProfile.user_id == User.id)
        .outerjoin(
            PatientClinicianCare,
            PatientClinicianCare.patient_id == PatientProfile.id,
        )
        .order_by(priority_order.asc(), PatientProfile.created_at.desc())
    )
    rows = (await db.execute(stmt)).all()

    summaries: list[TriagePatientSummary] = []
    seen_ids: set[uuid.UUID] = set()

    for patient, user in rows:
        if patient.id in seen_ids:
            continue
        seen_ids.add(patient.id)

        latest_lab = (
            await db.execute(
                select(LabResult)
                .where(LabResult.patient_id == patient.id, LabResult.hitl_verified.is_(True))
                .order_by(desc(LabResult.test_date))
                .limit(1)
            )
        ).scalar_one_or_none()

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

        latest_pred = (
            await db.execute(
                select(UltrasoundPrediction)
                .join(UltrasoundStudy, UltrasoundPrediction.study_id == UltrasoundStudy.id)
                .where(UltrasoundStudy.patient_id == patient.id)
                .order_by(desc(UltrasoundPrediction.created_at))
                .limit(1)
            )
        ).scalar_one_or_none()

        latest_ml = (
            await db.execute(
                select(MLTrajectoryForecast)
                .where(MLTrajectoryForecast.patient_id == patient.id)
                .order_by(desc(MLTrajectoryForecast.generated_at))
                .limit(1)
            )
        ).scalar_one_or_none()

        summaries.append(
            TriagePatientSummary(
                patient_id=patient.id,
                full_name=user.full_name,
                email=user.email,
                biological_sex=patient.biological_sex,
                date_of_birth=patient.date_of_birth,
                diagnosis=patient.diagnosis,
                triage_status=patient.triage_status,
                latest_tsh=latest_lab.tsh_miu_l if latest_lab else None,
                latest_ft4=latest_lab.ft4_ng_dl if latest_lab else None,
                latest_test_date=latest_lab.test_date if latest_lab else None,
                active_drug=active_proto.drug_name if active_proto else None,
                active_dosage_mcg=active_proto.dosage_mcg if active_proto else None,
                latest_tirads=latest_pred.predicted_tirads if latest_pred else None,
                subtherapeutic_risk=(
                    latest_ml.subtherapeutic_risk_score if latest_ml else None
                ),
            )
        )

    return summaries


@router.get("/patients/{patient_id}/timeline", response_model=PatientTimelineResponse)
async def get_patient_longitudinal_timeline(
    patient_id: uuid.UUID,
    clinician: ClinicianProfile = Depends(get_current_clinician),
    db: AsyncSession = Depends(get_db),
):
    row = (
        await db.execute(
            select(PatientProfile, User)
            .join(User, PatientProfile.user_id == User.id)
            .where(PatientProfile.id == patient_id)
        )
    ).first()
    if not row:
        raise HTTPException(status_code=404, detail="Patient record not found.")

    patient, user = row

    labs = (
        await db.execute(
            select(LabResult)
            .where(LabResult.patient_id == patient.id, LabResult.hitl_verified.is_(True))
            .order_by(LabResult.test_date.asc())
        )
    ).scalars().all()

    titrations = (
        await db.execute(
            select(TitrationEvent)
            .where(TitrationEvent.patient_id == patient.id)
            .order_by(TitrationEvent.effective_date.asc())
        )
    ).scalars().all()

    symptoms = (
        await db.execute(
            select(SymptomLog)
            .where(SymptomLog.patient_id == patient.id)
            .order_by(SymptomLog.log_date.asc())
        )
    ).scalars().all()

    return PatientTimelineResponse(
        patient_id=patient.id,
        full_name=user.full_name,
        diagnosis=patient.diagnosis,
        triage_status=patient.triage_status,
        known_allergies=patient.known_allergies,
        lab_series=[
            LongitudinalDataPoint(
                test_date=item.test_date,
                tsh_miu_l=item.tsh_miu_l,
                ft4_ng_dl=item.ft4_ng_dl,
                ft3_pg_ml=item.ft3_pg_ml,
                anti_tpo_iu_ml=item.anti_tpo_iu_ml,
            )
            for item in labs
        ],
        titration_pins=[
            TitrationPinResponse(
                id=t.id,
                patient_id=t.patient_id,
                protocol_id=t.protocol_id,
                clinician_id=t.clinician_id,
                previous_dosage_mcg=t.previous_dosage_mcg,
                new_dosage_mcg=t.new_dosage_mcg,
                effective_date=t.effective_date,
                clinical_rationale=t.clinical_rationale,
                created_at=t.created_at,
            )
            for t in titrations
        ],
        symptom_series=[
            SymptomTrendPoint(
                log_date=s.log_date,
                fatigue_score=s.fatigue_score,
                joint_pain_score=s.joint_pain_score,
                cold_intolerance=s.cold_intolerance,
                weight_kg=s.weight_kg,
            )
            for s in symptoms
        ],
    )


@router.post(
    "/patients/{patient_id}/titrate",
    response_model=TitrationPinResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_titration_milestone_pin(
    patient_id: uuid.UUID,
    payload: TitrationPinCreate,
    clinician: ClinicianProfile = Depends(get_current_clinician),
    db: AsyncSession = Depends(get_db),
):
    patient = (
        await db.execute(select(PatientProfile).where(PatientProfile.id == patient_id))
    ).scalar_one_or_none()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient record not found.")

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

    previous_dosage = Decimal("0.00")
    if active_proto:
        previous_dosage = active_proto.dosage_mcg
        active_proto.is_active = False

    new_proto = MedicationProtocol(
        patient_id=patient.id,
        drug_name=payload.drug_name,
        dosage_mcg=payload.new_dosage_mcg,
        is_active=True,
    )
    db.add(new_proto)
    await db.flush()

    pin = TitrationEvent(
        patient_id=patient.id,
        protocol_id=new_proto.id,
        clinician_id=clinician.id,
        previous_dosage_mcg=previous_dosage,
        new_dosage_mcg=payload.new_dosage_mcg,
        effective_date=payload.effective_date,
        clinical_rationale=payload.clinical_rationale,
    )
    db.add(pin)
    await db.commit()
    await db.refresh(pin)
    return pin


@router.get("/patients/{patient_id}/summary.pdf")
async def export_clinical_referral_pdf(
    patient_id: uuid.UUID,
    clinician: ClinicianProfile = Depends(get_current_clinician),
    db: AsyncSession = Depends(get_db),
):
    timeline = await get_patient_longitudinal_timeline(patient_id, clinician, db)

    lab_rows = "".join(
        f"<tr><td>{r.test_date}</td><td>{r.tsh_miu_l or '-'}</td>"
        f"<td>{r.ft4_ng_dl or '-'}</td><td>{r.ft3_pg_ml or '-'}</td>"
        f"<td>{r.anti_tpo_iu_ml or '-'}</td></tr>"
        for r in timeline.lab_series
    ) or "<tr><td colspan='5'>No verified laboratory records available.</td></tr>"

    titration_rows = "".join(
        f"<tr><td>{t.effective_date}</td><td>{t.previous_dosage_mcg} mcg &rarr; {t.new_dosage_mcg} mcg</td>"
        f"<td>{t.clinical_rationale or ''}</td></tr>"
        for t in timeline.titration_pins
    ) or "<tr><td colspan='3'>No dosage titration adjustments recorded.</td></tr>"

    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
      <meta charset="utf-8" />
      <style>
        body {{ font-family: Helvetica, Arial, sans-serif; color: #0f172a; padding: 28px; font-size: 12px; }}
        h1 {{ color: #0369a1; border-bottom: 2px solid #0369a1; padding-bottom: 6px; font-size: 18px; }}
        h2 {{ color: #1e293b; margin-top: 20px; font-size: 14px; }}
        .meta {{ background: #f8fafc; padding: 12px; border: 1px solid #e2e8f0; border-radius: 6px; margin-bottom: 16px; }}
        table {{ width: 100%; border-collapse: collapse; margin-top: 8px; }}
        th, td {{ border: 1px solid #cbd5e1; padding: 6px 8px; text-align: left; }}
        th {{ background: #f1f5f9; font-weight: bold; }}
        .footer {{ margin-top: 28px; font-size: 10px; color: #64748b; }}
      </style>
    </head>
    <body>
      <h1>ThyroCore &mdash; Endocrine Clinical Referral Summary</h1>
      <div class="meta">
        <strong>Patient:</strong> {timeline.full_name} &nbsp;|&nbsp;
        <strong>Diagnosis:</strong> {timeline.diagnosis} &nbsp;|&nbsp;
        <strong>Triage Status:</strong> {timeline.triage_status}<br/>
        <strong>Known Allergies:</strong> {", ".join(timeline.known_allergies) if timeline.known_allergies else "None documented"}<br/>
        <strong>Generated At:</strong> {datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")}
      </div>

      <h2>1. Verified Longitudinal Thyroid Biomarker Panel (HITL Confirmed)</h2>
      <table>
        <thead>
          <tr><th>Test Date</th><th>TSH (mIU/L)</th><th>Free T4 (ng/dL)</th><th>Free T3 (pg/mL)</th><th>Anti-TPO (IU/mL)</th></tr>
        </thead>
        <tbody>{lab_rows}</tbody>
      </table>

      <h2>2. Levothyroxine Titration Audit Trail</h2>
      <table>
        <thead>
          <tr><th>Effective Date</th><th>Dosage Adjustment</th><th>Clinical Rationale</th></tr>
        </thead>
        <tbody>{titration_rows}</tbody>
      </table>

      <div class="footer">
        Generated by ThyroCore Clinical Informatics Platform. All laboratory entries verified via Human-in-the-Loop validation.
      </div>
    </body>
    </html>
    """

    pdf_bytes = HTML(string=html_content).write_pdf()
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="ThyroCore_Summary_{patient_id}.pdf"'
        },
    )
