"""FastAPI dependency providers: db session, arq queue pool."""

from collections.abc import AsyncIterator
from typing import Annotated

from arq import create_pool
from arq.connections import ArqRedis, RedisSettings
from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from repopilot_core.db import get_session_factory
from repopilot_core.settings import get_settings


async def get_db() -> AsyncIterator[AsyncSession]:
    async with get_session_factory()() as session:
        yield session


async def get_queue(request: Request) -> ArqRedis:
    """arq pool created once per process and stored on app state."""
    pool: ArqRedis | None = getattr(request.app.state, "arq_pool", None)
    if pool is None:
        pool = await create_pool(RedisSettings.from_dsn(str(get_settings().redis_url)))
        request.app.state.arq_pool = pool
    return pool


DbSession = Annotated[AsyncSession, Depends(get_db)]
Queue = Annotated[ArqRedis, Depends(get_queue)]
