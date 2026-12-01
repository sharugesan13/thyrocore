import uuid
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    Time,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('PATIENT', 'CLINICIAN', 'ADMIN')", name="ck_users_role"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    patient_profile: Mapped["PatientProfile | None"] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    clinician_profile: Mapped["ClinicianProfile | None"] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )


class PatientProfile(Base):
    __tablename__ = "patient_profiles"
    __table_args__ = (
        CheckConstraint(
            "biological_sex IN ('FEMALE', 'MALE', 'INTERSEX')",
            name="ck_patient_biological_sex",
        ),
        CheckConstraint(
            "diagnosis IN ('HYPOTHYROIDISM', 'HASHIMOTOS', 'SUBCLINICAL', 'POST_THYROIDECTOMY')",
            name="ck_patient_diagnosis",
        ),
        CheckConstraint(
            "triage_status IN ('STABLE', 'MONITOR', 'CRITICAL')",
            name="ck_patient_triage_status",
        ),
        Index(
            "idx_patient_triage_status",
            "triage_status",
            postgresql_where=text("triage_status IN ('MONITOR', 'CRITICAL')"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    date_of_birth: Mapped[date] = mapped_column(Date, nullable=False)
    biological_sex: Mapped[str] = mapped_column(String(15), nullable=False)
    diagnosis: Mapped[str] = mapped_column(String(30), nullable=False)
    known_allergies: Mapped[list[str]] = mapped_column(
        ARRAY(Text), nullable=False, server_default=text("'{}'")
    )
    triage_status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="STABLE")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped["User"] = relationship(back_populates="patient_profile")
    medication_protocols: Mapped[list["MedicationProtocol"]] = relationship(
        back_populates="patient", cascade="all, delete-orphan"
    )
    lab_documents: Mapped[list["LabDocument"]] = relationship(
        back_populates="patient", cascade="all, delete-orphan"
    )
    lab_results: Mapped[list["LabResult"]] = relationship(
        back_populates="patient", cascade="all, delete-orphan"
    )
    titration_events: Mapped[list["TitrationEvent"]] = relationship(
        back_populates="patient", cascade="all, delete-orphan"
    )
    symptom_logs: Mapped[list["SymptomLog"]] = relationship(
        back_populates="patient", cascade="all, delete-orphan"
    )
    ultrasound_studies: Mapped[list["UltrasoundStudy"]] = relationship(
        back_populates="patient", cascade="all, delete-orphan"
    )
    ml_forecasts: Mapped[list["MLTrajectoryForecast"]] = relationship(
        back_populates="patient", cascade="all, delete-orphan"
    )


class ClinicianProfile(Base):
    __tablename__ = "clinician_profiles"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    medical_license_no: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    specialty: Mapped[str] = mapped_column(String(100), nullable=False, server_default="Endocrinology")
    hospital_affiliation: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped["User"] = relationship(back_populates="clinician_profile")


class PatientClinicianCare(Base):
    __tablename__ = "patient_clinician_care"
    __table_args__ = (
        UniqueConstraint("patient_id", "clinician_id", name="uq_patient_clinician_pair"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    patient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("patient_profiles.id", ondelete="CASCADE"), nullable=False
    )
    clinician_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("clinician_profiles.id", ondelete="CASCADE"), nullable=False
    )
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("TRUE"))
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MedicationProtocol(Base):
    __tablename__ = "medication_protocols"
    __table_args__ = (CheckConstraint("dosage_mcg > 0", name="ck_protocol_dosage_positive"),)

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    patient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("patient_profiles.id", ondelete="CASCADE"), nullable=False
    )
    drug_name: Mapped[str] = mapped_column(
        String(100), nullable=False, server_default="Levothyroxine"
    )
    dosage_mcg: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    scheduled_alarm_time: Mapped[time] = mapped_column(
        Time, nullable=False, server_default=text("'06:30:00'")
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("TRUE"))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    patient: Mapped["PatientProfile"] = relationship(back_populates="medication_protocols")
    logs: Mapped[list["MedicationLog"]] = relationship(
        back_populates="protocol", cascade="all, delete-orphan"
    )


class MedicationLog(Base):
    __tablename__ = "medication_logs"
    __table_args__ = (
        CheckConstraint("status IN ('TAKEN', 'MISSED', 'DELAYED')", name="ck_med_log_status"),
        UniqueConstraint("protocol_id", "log_date", name="uq_protocol_log_date"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    protocol_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("medication_protocols.id", ondelete="CASCADE"), nullable=False
    )
    log_date: Mapped[date] = mapped_column(Date, nullable=False)
    taken_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    fasted_compliant: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("TRUE")
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False)

    protocol: Mapped["MedicationProtocol"] = relationship(back_populates="logs")


class TitrationEvent(Base):
    __tablename__ = "titration_events"
    __table_args__ = (
        CheckConstraint("previous_dosage_mcg >= 0", name="ck_titration_prev_dosage"),
        CheckConstraint("new_dosage_mcg > 0", name="ck_titration_new_dosage"),
        Index("idx_titration_events_patient_date", "patient_id", text("effective_date DESC")),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    patient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("patient_profiles.id", ondelete="CASCADE"), nullable=False
    )
    protocol_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("medication_protocols.id", ondelete="CASCADE"), nullable=False
    )
    clinician_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("clinician_profiles.id", ondelete="RESTRICT"), nullable=False
    )
    previous_dosage_mcg: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    new_dosage_mcg: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    effective_date: Mapped[date] = mapped_column(Date, nullable=False)
    clinical_rationale: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    patient: Mapped["PatientProfile"] = relationship(back_populates="titration_events")


class LabDocument(Base):
    __tablename__ = "lab_documents"
    __table_args__ = (
        CheckConstraint(
            "ocr_status IN ('QUEUED', 'PROCESSING', 'AWAITING_HITL', 'VERIFIED', 'FAILED')",
            name="ck_lab_doc_ocr_status",
        ),
        Index(
            "idx_lab_documents_ocr_status",
            "ocr_status",
            postgresql_where=text("ocr_status IN ('QUEUED', 'PROCESSING', 'AWAITING_HITL')"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    patient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("patient_profiles.id", ondelete="CASCADE"), nullable=False
    )
    minio_object_key: Mapped[str] = mapped_column(String(512), nullable=False)
    ocr_status: Mapped[str] = mapped_column(String(25), nullable=False, server_default="QUEUED")
    raw_ocr_payload: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    patient: Mapped["PatientProfile"] = relationship(back_populates="lab_documents")
    lab_results: Mapped[list["LabResult"]] = relationship(back_populates="source_document")


class LabResult(Base):
    __tablename__ = "lab_results"
    __table_args__ = (
        CheckConstraint("tsh_miu_l >= 0", name="ck_lab_tsh_non_neg"),
        CheckConstraint("ft4_ng_dl >= 0", name="ck_lab_ft4_non_neg"),
        CheckConstraint("ft3_pg_ml >= 0", name="ck_lab_ft3_non_neg"),
        CheckConstraint("anti_tpo_iu_ml >= 0", name="ck_lab_anti_tpo_non_neg"),
        CheckConstraint("hitl_verified = TRUE", name="ck_lab_hitl_verified_gate"),
        Index("idx_lab_results_patient_date", "patient_id", text("test_date DESC")),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    patient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("patient_profiles.id", ondelete="CASCADE"), nullable=False
    )
    source_document_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("lab_documents.id", ondelete="SET NULL")
    )
    test_date: Mapped[date] = mapped_column(Date, nullable=False)
    tsh_miu_l: Mapped[Decimal | None] = mapped_column(Numeric(7, 3))
    ft4_ng_dl: Mapped[Decimal | None] = mapped_column(Numeric(6, 3))
    ft3_pg_ml: Mapped[Decimal | None] = mapped_column(Numeric(6, 3))
    anti_tpo_iu_ml: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    hitl_verified: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("FALSE")
    )
    verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    patient: Mapped["PatientProfile"] = relationship(back_populates="lab_results")
    source_document: Mapped["LabDocument | None"] = relationship(back_populates="lab_results")


class SymptomLog(Base):
    __tablename__ = "symptom_logs"
    __table_args__ = (
        CheckConstraint("fatigue_score BETWEEN 1 AND 10", name="ck_symptom_fatigue"),
        CheckConstraint("joint_pain_score BETWEEN 1 AND 10", name="ck_symptom_joint_pain"),
        CheckConstraint("weight_kg > 0", name="ck_symptom_weight_positive"),
        UniqueConstraint("patient_id", "log_date", name="uq_symptom_patient_date"),
        Index("idx_symptom_logs_patient_date", "patient_id", text("log_date DESC")),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    patient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("patient_profiles.id", ondelete="CASCADE"), nullable=False
    )
    log_date: Mapped[date] = mapped_column(Date, nullable=False)
    fatigue_score: Mapped[int | None] = mapped_column(SmallInteger)
    joint_pain_score: Mapped[int | None] = mapped_column(SmallInteger)
    cold_intolerance: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("FALSE")
    )
    weight_kg: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    notes: Mapped[str | None] = mapped_column(Text)

    patient: Mapped["PatientProfile"] = relationship(back_populates="symptom_logs")


class UltrasoundStudy(Base):
    __tablename__ = "ultrasound_studies"
    __table_args__ = (
        CheckConstraint(
            "nodule_location IN ('LEFT_LOBE', 'RIGHT_LOBE', 'ISTHMUS', 'BILATERAL')",
            name="ck_us_nodule_location",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    patient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("patient_profiles.id", ondelete="CASCADE"), nullable=False
    )
    minio_image_key: Mapped[str] = mapped_column(String(512), nullable=False)
    nodule_location: Mapped[str | None] = mapped_column(String(30))
    scan_date: Mapped[date] = mapped_column(Date, nullable=False)
    radiologist_notes: Mapped[str | None] = mapped_column(Text)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    patient: Mapped["PatientProfile"] = relationship(back_populates="ultrasound_studies")
    predictions: Mapped[list["UltrasoundPrediction"]] = relationship(
        back_populates="study", cascade="all, delete-orphan"
    )


class UltrasoundPrediction(Base):
    __tablename__ = "ultrasound_predictions"
    __table_args__ = (
        CheckConstraint(
            "predicted_tirads IN ('TR1', 'TR2', 'TR3', 'TR4', 'TR5')",
            name="ck_us_pred_tirads",
        ),
        CheckConstraint(
            "malignancy_prob BETWEEN 0.0000 AND 1.0000",
            name="ck_us_pred_prob",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    study_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ultrasound_studies.id", ondelete="CASCADE"), nullable=False
    )
    model_version: Mapped[str] = mapped_column(String(100), nullable=False)
    predicted_tirads: Mapped[str] = mapped_column(String(10), nullable=False)
    malignancy_prob: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    roi_bbox_coords: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    gradcam_overlay_key: Mapped[str | None] = mapped_column(String(512))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    study: Mapped["UltrasoundStudy"] = relationship(back_populates="predictions")


class MLTrajectoryForecast(Base):
    __tablename__ = "ml_trajectory_forecasts"
    __table_args__ = (
        CheckConstraint(
            "subtherapeutic_risk_score BETWEEN 0.0000 AND 1.0000",
            name="ck_ml_subtherapeutic_risk",
        ),
        CheckConstraint("est_weeks_to_euthyroid >= 0", name="ck_ml_est_weeks"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    patient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("patient_profiles.id", ondelete="CASCADE"), nullable=False
    )
    model_version: Mapped[str] = mapped_column(String(100), nullable=False)
    subtherapeutic_risk_score: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    est_weeks_to_euthyroid: Mapped[int | None] = mapped_column(SmallInteger)
    shap_feature_weights: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    patient: Mapped["PatientProfile"] = relationship(back_populates="ml_forecasts")


class GuidelineEmbedding(Base):
    __tablename__ = "guideline_embeddings"
    __table_args__ = (
        CheckConstraint(
            "category IN ('DIETARY', 'DRUG_INTERACTION', 'CLINICAL_GUIDELINE')",
            name="ck_guideline_category",
        ),
        Index(
            "idx_guideline_embeddings_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_with={"m": 16, "ef_construction": 64},
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    source_title: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    chunk_content: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list[float]] = mapped_column(Vector(1536), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
