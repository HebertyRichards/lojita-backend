from typing import Annotated

from fastapi import APIRouter, Depends

from schemas.health import HealthOutput
from services.health_service import HealthService

router = APIRouter()


@router.get("/health")
async def health(service: Annotated[HealthService, Depends()]) -> HealthOutput:
    return await service.check()
