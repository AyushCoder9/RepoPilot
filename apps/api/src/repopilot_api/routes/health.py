"""Liveness and readiness probes.

/healthz answers "is the process up"; /readyz will grow checks for DB,
Redis, and LLM provider reachability as those dependencies land.
"""

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    status: Literal["ok"]


@router.get("/healthz")
async def healthz() -> HealthResponse:
    return HealthResponse(status="ok")


@router.get("/readyz")
async def readyz() -> HealthResponse:
    return HealthResponse(status="ok")
