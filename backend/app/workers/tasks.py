import uuid
from datetime import datetime, timezone
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.models.entities import LabDocument
from app.services.ocr_pipeline import extract_text_dual_path, parse_thyroid_biomarkers
from app.services.storage_service import download_bytes_from_minio
from app.workers.celery_app import celery_app

SYNC_DATABASE_URL = settings.DATABASE_URL.replace("+asyncpg", "+psycopg2")
sync_engine = create_engine(SYNC_DATABASE_URL, pool_pre_ping=True)
SyncSessionLocal = sessionmaker(bind=sync_engine, autocommit=False, autoflush=False)


@celery_app.task(bind=True, name="process_lab_document")
def process_lab_document_task(self, document_id: str, filename: str) -> dict:
    db = SyncSessionLocal()
    doc_uuid = uuid.UUID(document_id)
    try:
        doc = db.query(LabDocument).filter(LabDocument.id == doc_uuid).first()
        if not doc:
            return {"status": "NOT_FOUND", "document_id": document_id}

        doc.ocr_status = "PROCESSING"
        db.commit()

        file_bytes = download_bytes_from_minio(settings.MINIO_BUCKET_LABS, doc.minio_object_key)
        raw_text, extraction_mode = extract_text_dual_path(file_bytes, filename)
        structured_payload = parse_thyroid_biomarkers(raw_text)
        structured_payload["extraction_mode"] = extraction_mode

        doc.raw_ocr_payload = structured_payload
        doc.ocr_status = "AWAITING_HITL"
        doc.processed_at = datetime.now(timezone.utc)
        db.commit()

        return {"status": "AWAITING_HITL", "document_id": document_id}
    except Exception as exc:
        db.rollback()
        doc = db.query(LabDocument).filter(LabDocument.id == doc_uuid).first()
        if doc:
            doc.ocr_status = "FAILED"
            doc.raw_ocr_payload = {"error": str(exc)}
            db.commit()
        raise
    finally:
        db.close()
