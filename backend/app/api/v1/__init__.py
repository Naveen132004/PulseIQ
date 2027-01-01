from fastapi import APIRouter

from app.api.v1 import (
    admin,
    auth,
    directory,
    doctor,
    health_data,
    hospital,
    notices,
    patient,
    patient_care,
    personal,
    records,
    safety,
)

router = APIRouter(prefix="/api/v1")
for module in (
    auth,
    notices,
    patient,
    records,
    health_data,
    safety,
    personal,
    patient_care,
    directory,
    doctor,
    hospital,
    admin,
):
    router.include_router(module.router)
