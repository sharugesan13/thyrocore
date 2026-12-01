import asyncio
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from sqlalchemy import select
from app.core.database import AsyncSessionLocal
from app.core.security import get_password_hash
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


async def seed():
    async with AsyncSessionLocal() as db:
        existing = await db.execute(select(User).where(User.email == "dr.nimesha@thyrocore.io"))
        if existing.scalar_one_or_none():
            print("Demo dataset already seeded.")
            return

        clinician_user = User(
            email="dr.nimesha@thyrocore.io",
            password_hash=get_password_hash("Clinician123!"),
            role="CLINICIAN",
            full_name="Dr. Nimesha Hewawasm",
        )
        db.add(clinician_user)
        await db.flush()

        clinician = ClinicianProfile(
            user_id=clinician_user.id,
            medical_license_no="SLMC-ENDO-8841",
            specialty="Endocrinology & Metabolism",
            hospital_affiliation="National Endocrine & Thyroid Clinic",
        )
        db.add(clinician)
        await db.flush()

        p1_user = User(
            email="sarah.jenkins@thyrocore.io",
            password_hash=get_password_hash("Patient123!"),
            role="PATIENT",
            full_name="Sarah Jenkins",
        )
        db.add(p1_user)
        await db.flush()

        p1 = PatientProfile(
            user_id=p1_user.id,
            date_of_birth=date(1988, 4, 19),
            biological_sex="FEMALE",
            diagnosis="HASHIMOTOS",
            known_allergies=["Soy Lecithin", "Lactose Excipients"],
            triage_status="CRITICAL",
        )
        db.add(p1)
        await db.flush()

        db.add(PatientClinicianCare(patient_id=p1.id, clinician_id=clinician.id, is_primary=True))

        proto1_old = MedicationProtocol(
            patient_id=p1.id,
            drug_name="Levothyroxine",
            dosage_mcg=Decimal("50.00"),
            is_active=False,
            started_at=datetime.now(timezone.utc) - timedelta(days=240),
        )
        proto1_curr = MedicationProtocol(
            patient_id=p1.id,
            drug_name="Levothyroxine",
            dosage_mcg=Decimal("75.00"),
            is_active=True,
            started_at=datetime.now(timezone.utc) - timedelta(days=120),
        )
        db.add_all([proto1_old, proto1_curr])
        await db.flush()

        db.add(
            TitrationEvent(
                patient_id=p1.id,
                protocol_id=proto1_curr.id,
                clinician_id=clinician.id,
                previous_dosage_mcg=Decimal("50.00"),
                new_dosage_mcg=Decimal("75.00"),
                effective_date=date.today() - timedelta(days=120),
                clinical_rationale="Persistent TSH elevation (16.4 mIU/L) on 50 mcg; titrated to 75 mcg fasting.",
            )
        )

        p1_labs = [
            (240, "18.200", "0.680", "2.100", "412.00"),
            (180, "16.400", "0.740", "2.250", "395.00"),
            (90, "11.800", "0.860", "2.480", "360.00"),
            (14, "12.900", "0.820", "2.350", "378.00"),
        ]
        for days_ago, tsh, ft4, ft3, tpo in p1_labs:
            db.add(
                LabResult(
                    patient_id=p1.id,
                    test_date=date.today() - timedelta(days=days_ago),
                    tsh_miu_l=Decimal(tsh),
                    ft4_ng_dl=Decimal(ft4),
                    ft3_pg_ml=Decimal(ft3),
                    anti_tpo_iu_ml=Decimal(tpo),
                    hitl_verified=True,
                )
            )

        for days_ago, fatigue, joint, cold, weight in [
            (60, 8, 7, True, "74.50"),
            (30, 7, 6, True, "74.10"),
            (7, 8, 7, True, "74.80"),
        ]:
            db.add(
                SymptomLog(
                    patient_id=p1.id,
                    log_date=date.today() - timedelta(days=days_ago),
                    fatigue_score=fatigue,
                    joint_pain_score=joint,
                    cold_intolerance=cold,
                    weight_kg=Decimal(weight),
                    notes="Morning sluggishness and cold hands.",
                )
            )

        us1 = UltrasoundStudy(
            patient_id=p1.id,
            minio_image_key=f"patients/{p1.id}/ultrasounds/ddti_case_01.png",
            nodule_location="RIGHT_LOBE",
            scan_date=date.today() - timedelta(days=45),
            radiologist_notes="Solid hypoechoic right lobe nodule, 1.4 cm, smooth margins.",
        )
        db.add(us1)
        await db.flush()

        db.add(
            UltrasoundPrediction(
                study_id=us1.id,
                model_version="ResNet50-TIRADS-v1",
                predicted_tirads="TR4",
                malignancy_prob=Decimal("0.6840"),
                roi_bbox_coords={"x_min": 112, "y_min": 84, "x_max": 268, "y_max": 219},
            )
        )

        db.add(
            MLTrajectoryForecast(
                patient_id=p1.id,
                model_version="XGBoost-Biomarker-v1",
                subtherapeutic_risk_score=Decimal("0.8420"),
                est_weeks_to_euthyroid=10,
                shap_feature_weights={
                    "latest_tsh": 0.48,
                    "dosage_per_kg": -0.22,
                    "ft4_slope": -0.14,
                    "anti_tpo": 0.11,
                },
            )
        )

        p2_user = User(
            email="amara.perera@thyrocore.io",
            password_hash=get_password_hash("Patient123!"),
            role="PATIENT",
            full_name="Amara Perera",
        )
        db.add(p2_user)
        await db.flush()

        p2 = PatientProfile(
            user_id=p2_user.id,
            date_of_birth=date(1992, 9, 11),
            biological_sex="FEMALE",
            diagnosis="HYPOTHYROIDISM",
            known_allergies=[],
            triage_status="STABLE",
        )
        db.add(p2)
        await db.flush()

        db.add(PatientClinicianCare(patient_id=p2.id, clinician_id=clinician.id, is_primary=True))

        proto2 = MedicationProtocol(
            patient_id=p2.id,
            drug_name="Levothyroxine",
            dosage_mcg=Decimal("88.00"),
            is_active=True,
        )
        db.add(proto2)
        await db.flush()

        db.add(
            TitrationEvent(
                patient_id=p2.id,
                protocol_id=proto2.id,
                clinician_id=clinician.id,
                previous_dosage_mcg=Decimal("50.00"),
                new_dosage_mcg=Decimal("88.00"),
                effective_date=date.today() - timedelta(days=150),
                clinical_rationale="Titrated to 88 mcg; achieved optimal euthyroid target window.",
            )
        )

        for days_ago, tsh, ft4, ft3 in [
            (210, "9.450", "0.790", "2.300"),
            (120, "4.200", "1.120", "2.950"),
            (30, "1.850", "1.340", "3.400"),
        ]:
            db.add(
                LabResult(
                    patient_id=p2.id,
                    test_date=date.today() - timedelta(days=days_ago),
                    tsh_miu_l=Decimal(tsh),
                    ft4_ng_dl=Decimal(ft4),
                    ft3_pg_ml=Decimal(ft3),
                    hitl_verified=True,
                )
            )

        await db.commit()
        print("Seeded clinician and 2 longitudinal patients successfully.")


if __name__ == "__main__":
    asyncio.run(seed())
