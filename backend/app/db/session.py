import os
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import get_settings

# On some Windows systems an antivirus (e.g. Avast `aswMonFltProxy`) registers an
# SSLKEYLOGFILE entry that asyncpg tries to open via the stdlib ssl module,
# which then fails with PermissionError. We're connecting to a local Postgres
# cluster without TLS, so unset the env var and explicitly disable SSL below.
os.environ.pop("SSLKEYLOGFILE", None)

_settings = get_settings()

engine = create_async_engine(
    _settings.DATABASE_URL,
    echo=False,
    pool_pre_ping=True,
    connect_args={"ssl": False},
)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session
