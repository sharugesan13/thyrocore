import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_patient
from app.core.config import settings
from app.core.database import get_db
from app.models.entities import LabDocument, LabResult, PatientProfile, SymptomLog
from app.schemas.auth_and_labs import (
    HITLVerifyRequest,
    LabDocumentStatusResponse,
    LabResultResponse,
)
from app.services.rag_service import (
    DietaryQueryRequest,
    DietaryQueryResponse,
    query_dietary_rag,
)
from app.services.storage_service import upload_bytes_to_minio
from app.workers.tasks import process_lab_document_task

router = APIRouter(prefix="/patient", tags=["Patient Portal"])

ALLOWED_EXTENSIONS = {"pdf", "png", "jpg", "jpeg"}


class SymptomLogCreate(BaseModel):
    fatigue: int = Field(..., ge=1, le=5)
    cold_intolerance: int = Field(..., ge=1, le=5)
    joint_pain: int = Field(..., ge=1, le=5)
    weight_kg: float | None = Field(default=None, gt=20, lt=350)


@router.post(
    "/labs/upload",
    response_model=LabDocumentStatusResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def upload_lab_report(
    file: UploadFile = File(...),
    patient: PatientProfile = Depends(get_current_patient),
    db: AsyncSession = Depends(get_db),
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename.")
    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Only PDF, PNG, JPG, and JPEG are supported.")

    raw_bytes = await file.read()
    object_key = f"patients/{patient.id}/labs/{uuid.uuid4()}.{ext}"
    upload_bytes_to_minio(
        bucket=settings.MINIO_BUCKET_LABS,
        object_key=object_key,
        data=raw_bytes,
        content_type=file.content_type or "application/octet-stream",
    )

    lab_doc = LabDocument(
        patient_id=patient.id,
        minio_object_key=object_key,
        ocr_status="QUEUED",
    )
    db.add(lab_doc)
    await db.commit()
    await db.refresh(lab_doc)

    process_lab_document_task.delay(str(lab_doc.id), file.filename)
    return lab_doc


@router.get("/labs/{document_id}", response_model=LabDocumentStatusResponse)
async def get_lab_document_status(
    document_id: uuid.UUID,
    patient: PatientProfile = Depends(get_current_patient),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(LabDocument).where(
            LabDocument.id == document_id,
            LabDocument.patient_id == patient.id,
        )
    )
    lab_doc = result.scalar_one_or_none()
    if not lab_doc:
        raise HTTPException(status_code=404, detail="Lab document not found.")
    return lab_doc


@router.post(
    "/labs/{document_id}/verify",
    response_model=LabResultResponse,
    status_code=status.HTTP_201_CREATED,
)
async def verify_and_commit_lab_results(
    document_id: uuid.UUID,
    payload: HITLVerifyRequest,
    patient: PatientProfile = Depends(get_current_patient),
    db: AsyncSession = Depends(get_db),
):
    if not payload.confirm_accuracy:
        raise HTTPException(
            status_code=422,
            detail="HITL Safety Gate: confirm_accuracy must be true before committing.",
        )

    result = await db.execute(
        select(LabDocument).where(
            LabDocument.id == document_id,
            LabDocument.patient_id == patient.id,
        )
    )
    lab_doc = result.scalar_one_or_none()
    if not lab_doc:
        raise HTTPException(status_code=404, detail="Staged lab document not found.")
    if lab_doc.ocr_status == "VERIFIED":
        raise HTTPException(status_code=409, detail="Document has already been verified.")

    lab_result = LabResult(
        patient_id=patient.id,
        source_document_id=lab_doc.id,
        test_date=payload.test_date,
        tsh_miu_l=payload.tsh_miu_l,
        ft4_ng_dl=payload.ft4_ng_dl,
        ft3_pg_ml=payload.ft3_pg_ml,
        anti_tpo_iu_ml=payload.anti_tpo_iu_ml,
        hitl_verified=True,
        verified_at=datetime.now(timezone.utc),
    )
    lab_doc.ocr_status = "VERIFIED"
    db.add(lab_result)
    await db.commit()
    await db.refresh(lab_result)

    if payload.tsh_miu_l is not None and payload.tsh_miu_l > 10:
        patient.triage_status = "CRITICAL"
    elif payload.tsh_miu_l is not None and payload.tsh_miu_l > 4.5:
        patient.triage_status = "MONITOR"

    return lab_result


@router.get("/labs", response_model=list[LabResultResponse])
async def list_verified_lab_history(
    patient: PatientProfile = Depends(get_current_patient),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(LabResult)
        .where(LabResult.patient_id == patient.id, LabResult.hitl_verified.is_(True))
        .order_by(LabResult.test_date.asc())
    )
    return list(result.scalars().all())


@router.post("/symptoms", status_code=status.HTTP_201_CREATED)
async def log_daily_symptoms(
    payload: SymptomLogCreate,
    patient: PatientProfile = Depends(get_current_patient),
    db: AsyncSession = Depends(get_db),
):
    entry = SymptomLog(
        patient_id=patient.id,
        log_date=date.today(),
        fatigue=payload.fatigue,
        cold_intolerance=payload.cold_intolerance,
        joint_pain=payload.joint_pain,
        weight_kg=Decimal(str(payload.weight_kg)) if payload.weight_kg else None,
    )
    db.add(entry)
    await db.commit()
    await db.refresh(entry)
    return {
        "id": str(entry.id),
        "log_date": str(entry.log_date),
        "fatigue": entry.fatigue,
        "cold_intolerance": entry.cold_intolerance,
        "joint_pain": entry.joint_pain,
        "weight_kg": float(entry.weight_kg) if entry.weight_kg else None,
    }


@router.get("/symptoms")
async def list_recent_symptoms(
    patient: PatientProfile = Depends(get_current_patient),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(SymptomLog)
            .where(SymptomLog.patient_id == patient.id)
            .order_by(desc(SymptomLog.log_date))
            .limit(7)
        )
    ).scalars().all()
    return [
        {
            "id": str(r.id),
            "log_date": str(r.log_date),
            "fatigue": r.fatigue,
            "cold_intolerance": r.cold_intolerance,
            "joint_pain": r.joint_pain,
            "weight_kg": float(r.weight_kg) if r.weight_kg else None,
        }
        for r in rows
    ]


@router.post("/nutrition-assistant", response_model=DietaryQueryResponse)
async def ask_dietary_assistant(
    payload: DietaryQueryRequest,
    patient: PatientProfile = Depends(get_current_patient),
    db: AsyncSession = Depends(get_db),
):
    return await query_dietary_rag(payload.question, db)
