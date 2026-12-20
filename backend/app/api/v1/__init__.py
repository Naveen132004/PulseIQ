from fastapi import APIRouter

from app.api.v1 import auth, patient, records

router = APIRouter(prefix="/api/v1")
router.include_router(auth.router)
router.include_router(patient.router)
router.include_router(records.router)
