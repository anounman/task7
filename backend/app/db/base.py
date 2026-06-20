"""SQLAlchemy engine, session factory, and declarative base."""
from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings

connect_args = {"check_same_thread": False} if settings.is_sqlite else {}

# In-memory SQLite ("sqlite://") lives inside a single connection — each new
# connection otherwise gets its own empty DB. StaticPool forces one shared
# connection so seeded data is visible to every request session.
is_memory = settings.database_url in ("sqlite://", "sqlite:///:memory:")
engine = create_engine(
    settings.database_url,
    connect_args=connect_args,
    poolclass=StaticPool if is_memory else None,
    pool_pre_ping=not is_memory,
    future=True,
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""


def get_db() -> Generator:
    """FastAPI dependency yielding a scoped DB session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create all tables. Idempotent."""
    from app.db import models  # noqa: F401  (register models)

    Base.metadata.create_all(bind=engine)
