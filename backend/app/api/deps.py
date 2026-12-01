import uuid
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.security import decode_access_token
from app.models.entities import ClinicianProfile, PatientProfile, User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.API_V1_PREFIX}/auth/login")


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    credentials_exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired authentication credentials.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    payload = decode_access_token(token)
    if not payload or "sub" not in payload:
        raise credentials_exc

    user_id = uuid.UUID(payload["sub"])
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise credentials_exc
    return user


async def get_current_patient(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PatientProfile:
    if user.role != "PATIENT":
        raise HTTPException(status_code=403, detail="Patient portal access required.")
    result = await db.execute(select(PatientProfile).where(PatientProfile.user_id == user.id))
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=404, detail="Patient profile not initialized.")
    return profile


async def get_current_clinician(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ClinicianProfile:
    if user.role != "CLINICIAN":
        raise HTTPException(status_code=403, detail="Endocrinologist access required.")
    result = await db.execute(select(ClinicianProfile).where(ClinicianProfile.user_id == user.id))
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=404, detail="Clinician profile not initialized.")
    return profile
