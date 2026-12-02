"""
SentinelAI — Database connection and session management.

Supports PostgreSQL as primary production datastore (architecture.md Section 4),
with automatic fallback to SQLite (aiosqlite) for zero-dependency local development
and testing when PostgreSQL is not running.
"""

import logging
from typing import AsyncGenerator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from sentinel.config import get_settings

logger = logging.getLogger("sentinel.database")
settings = get_settings()


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy models."""
    pass


def _create_engine_for_url(db_url: str) -> AsyncEngine:
    """Create appropriate async engine depending on URL dialect."""
    if db_url.startswith("sqlite"):
        return create_async_engine(
            db_url,
            echo=False,
            connect_args={"check_same_thread": False},
        )
    return create_async_engine(
        db_url,
        echo=settings.debug,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=10,
    )


# Active engine & session factory
engine: AsyncEngine = _create_engine_for_url(settings.database_url)
async_session_factory = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def init_db() -> None:
    """
    Initialize database connection and verify/create schema.
    PostgreSQL is primary. SQLite fallback is permitted only when environment in {'dev', 'test'};
    in 'prod', startup fails if PostgreSQL is unreachable.
    """
    global engine, async_session_factory
    active_settings = get_settings()

    if active_settings.environment == "prod" and str(engine.url).startswith("sqlite"):
        raise RuntimeError(
            "SQLite database URL is not permitted when ENV=prod; configure PostgreSQL."
        )

    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        logger.info(
            "Database connection established successfully: %s",
            engine.url.render_as_string(hide_password=True),
        )
    except Exception as exc:
        if active_settings.environment in {"dev", "test"} and (
            not engine.url.database or "sqlite" not in str(engine.url)
        ):
            fallback_url = "sqlite+aiosqlite:///./sentinelai.db"
            logger.warning(
                "Could not connect to PostgreSQL at %s: %s. "
                "Falling back to SQLite (%s) for %s environment.",
                engine.url.render_as_string(hide_password=True),
                exc,
                fallback_url,
                active_settings.environment,
            )
            engine = _create_engine_for_url(fallback_url)
            async_session_factory = async_sessionmaker(
                engine,
                class_=AsyncSession,
                expire_on_commit=False,
            )
        else:
            logger.error(
                "PostgreSQL connection failed in ENV=%s and SQLite fallback is disabled: %s",
                active_settings.environment,
                exc,
            )
            raise

    # Ensure all models are registered with Base metadata
    import sentinel.models  # noqa: F401

    # Ensure tables are created
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database schema validated/created.")

    # Seed default analysts if none exist
    await _seed_default_analysts()


async def _seed_default_analysts() -> None:
    """Seed initial analyst account if database has no analysts."""
    from sentinel.models.analyst import Analyst
    from sentinel.services.auth import hash_password
    from sqlalchemy import select

    async with async_session_factory() as session:
        result = await session.execute(select(Analyst).limit(1))
        existing = result.scalar_one_or_none()
        if existing is None:
            logger.info("Seeding default analyst operational account...")
            analyst = Analyst(
                name="Priya Sharma",
                email="analyst1@sentinel.ai",
                password_hash=hash_password("sentinel123"),
                role="analyst",
            )
            session.add(analyst)
            await session.commit()
            logger.info("Default analyst account created: analyst1@sentinel.ai")


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    FastAPI dependency yielding an async database session.
    """
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
