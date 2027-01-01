from fastapi import APIRouter

from app.api.v1 import (
    admin,
    auth,
    devices,
    directory,
    doctor,
    health_data,
    hospital,
    insights,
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
    devices,
    insights,
    safety,
    personal,
    patient_care,
    directory,
    doctor,
    hospital,
    admin,
):
    router.include_router(module.router)
router.include_router(devices.phone_router)
