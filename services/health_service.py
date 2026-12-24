import asyncio
from typing import Annotated

from fastapi import Depends
from redis.exceptions import RedisError
from sqlalchemy.exc import SQLAlchemyError

from helpers.error_codes import ErrorCode
from helpers.exceptions import AppException
from repositories.health_repository import HealthRepository
from schemas.health import HealthOutput


class HealthService:
    TIMEOUT = 5

    def __init__(self, repository: Annotated[HealthRepository, Depends()]):
        self.repository = repository

    async def check(self) -> HealthOutput:
        try:
            async with asyncio.timeout(self.TIMEOUT):
                await self.repository.ping()
        except (SQLAlchemyError, RedisError, OSError) as error:
            raise AppException(ErrorCode.SERVICE_UNAVAILABLE) from error
        return HealthOutput(status="ok")
