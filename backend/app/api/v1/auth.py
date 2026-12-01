from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import create_access_token, get_password_hash, verify_password
from app.models.entities import ClinicianProfile, PatientProfile, User
from app.schemas.auth_and_labs import TokenResponse, UserRegisterRequest

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register_user(payload: UserRegisterRequest, db: AsyncSession = Depends(get_db)):
    existing = await db.execute(select(User).where(User.email == payload.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Email already registered.")

    user = User(
        email=payload.email,
        password_hash=get_password_hash(payload.password),
        role=payload.role,
        full_name=payload.full_name,
    )
    db.add(user)
    await db.flush()

    if payload.role == "PATIENT":
        if not (payload.date_of_birth and payload.biological_sex and payload.diagnosis):
            raise HTTPException(
                status_code=422,
                detail="Patient registration requires date_of_birth, biological_sex, and diagnosis.",
            )
        db.add(
            PatientProfile(
                user_id=user.id,
                date_of_birth=payload.date_of_birth,
                biological_sex=payload.biological_sex,
                diagnosis=payload.diagnosis,
            )
        )
    elif payload.role == "CLINICIAN":
        if not payload.medical_license_no:
            raise HTTPException(
                status_code=422,
                detail="Clinician registration requires medical_license_no.",
            )
        db.add(
            ClinicianProfile(
                user_id=user.id,
                medical_license_no=payload.medical_license_no,
                specialty=payload.specialty,
                hospital_affiliation=payload.hospital_affiliation,
            )
        )

    await db.flush()
    token = create_access_token(subject=str(user.id), role=user.role)
    return TokenResponse(access_token=token, role=user.role, user_id=user.id)


@router.post("/login", response_model=TokenResponse)
async def login_user(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).where(User.email == form_data.username))
    user = result.scalar_one_or_none()
    if not user or not verify_password(form_data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Incorrect email or password.")

    token = create_access_token(subject=str(user.id), role=user.role)
    return TokenResponse(access_token=token, role=user.role, user_id=user.id)
