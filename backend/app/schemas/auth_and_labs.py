import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from pydantic import BaseModel, EmailStr, Field


class UserRegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    full_name: str = Field(min_length=2, max_length=150)
    role: Literal["PATIENT", "CLINICIAN"]
    date_of_birth: date | None = None
    biological_sex: Literal["FEMALE", "MALE", "INTERSEX"] | None = None
    diagnosis: Literal[
        "HYPOTHYROIDISM", "HASHIMOTOS", "SUBCLINICAL", "POST_THYROIDECTOMY"
    ] | None = None
    medical_license_no: str | None = None
    specialty: str = "Endocrinology"
    hospital_affiliation: str | None = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    user_id: uuid.UUID


class LabDocumentStatusResponse(BaseModel):
    id: uuid.UUID
    patient_id: uuid.UUID
    ocr_status: str
    raw_ocr_payload: dict | None = None
    uploaded_at: datetime
    processed_at: datetime | None = None


class HITLVerifyRequest(BaseModel):
    test_date: date
    tsh_miu_l: Decimal | None = Field(default=None, ge=0)
    ft4_ng_dl: Decimal | None = Field(default=None, ge=0)
    ft3_pg_ml: Decimal | None = Field(default=None, ge=0)
    anti_tpo_iu_ml: Decimal | None = Field(default=None, ge=0)
    confirm_accuracy: bool = Field(...)


class LabResultResponse(BaseModel):
    id: uuid.UUID
    patient_id: uuid.UUID
    source_document_id: uuid.UUID | None
    test_date: date
    tsh_miu_l: Decimal | None
    ft4_ng_dl: Decimal | None
    ft3_pg_ml: Decimal | None
    anti_tpo_iu_ml: Decimal | None
    hitl_verified: bool
    verified_at: datetime
