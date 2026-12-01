from fastapi import APIRouter
from app.api.v1 import analytics, auth, clinician, patient

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(patient.router)
api_router.include_router(clinician.router)
api_router.include_router(analytics.router)
