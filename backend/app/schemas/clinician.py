import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from pydantic import BaseModel, Field


class TriagePatientSummary(BaseModel):
    patient_id: uuid.UUID
    full_name: str
    email: str
    biological_sex: str
    date_of_birth: date
    diagnosis: str
    triage_status: Literal["STABLE", "MONITOR", "CRITICAL"]
    latest_tsh: Decimal | None = None
    latest_ft4: Decimal | None = None
    latest_test_date: date | None = None
    active_drug: str | None = None
    active_dosage_mcg: Decimal | None = None
    latest_tirads: str | None = None
    subtherapeutic_risk: Decimal | None = None


class TitrationPinCreate(BaseModel):
    new_dosage_mcg: Decimal = Field(..., gt=0)
    effective_date: date
    clinical_rationale: str = Field(..., min_length=3, max_length=2000)
    drug_name: str = "Levothyroxine"


class TitrationPinResponse(BaseModel):
    id: uuid.UUID
    patient_id: uuid.UUID
    protocol_id: uuid.UUID
    clinician_id: uuid.UUID
    previous_dosage_mcg: Decimal
    new_dosage_mcg: Decimal
    effective_date: date
    clinical_rationale: str | None
    created_at: datetime


class LongitudinalDataPoint(BaseModel):
    test_date: date
    tsh_miu_l: Decimal | None
    ft4_ng_dl: Decimal | None
    ft3_pg_ml: Decimal | None
    anti_tpo_iu_ml: Decimal | None


class SymptomTrendPoint(BaseModel):
    log_date: date
    fatigue_score: int | None
    joint_pain_score: int | None
    cold_intolerance: bool
    weight_kg: Decimal | None


class PatientTimelineResponse(BaseModel):
    patient_id: uuid.UUID
    full_name: str
    diagnosis: str
    triage_status: str
    known_allergies: list[str]
    lab_series: list[LongitudinalDataPoint]
    titration_pins: list[TitrationPinResponse]
    symptom_series: list[SymptomTrendPoint]
