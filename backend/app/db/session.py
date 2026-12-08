"""Engine/session management. The engine is created lazily: importing never connects."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from threading import RLock

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker
from starlette.requests import Request

logger = logging.getLogger("medirelay.db")


class Database:
    def __init__(self, url: str, *, connect_timeout_seconds: int = 3) -> None:
        self._url = url
        self._connect_timeout = connect_timeout_seconds
        self._engine: Engine | None = None
        self._sessionmaker: sessionmaker[Session] | None = None
        self._initialization_lock = RLock()

    @property
    def engine(self) -> Engine:
        with self._initialization_lock:
            if self._engine is None:
                self._engine = create_engine(
                    self._url,
                    pool_pre_ping=True,
                    connect_args={"connect_timeout": self._connect_timeout},
                )
            return self._engine

    def session(self) -> Session:
        with self._initialization_lock:
            if self._sessionmaker is None:
                self._sessionmaker = sessionmaker(bind=self.engine, expire_on_commit=False)
            return self._sessionmaker()

    def ping(self) -> bool:
        """True when `SELECT 1` succeeds. Errors are logged, never returned to clients."""
        try:
            with self.engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            return True
        except SQLAlchemyError as exc:
            logger.warning("Database ping failed: %s", type(exc).__name__)
            return False

    def dispose(self) -> None:
        with self._initialization_lock:
            if self._engine is not None:
                self._engine.dispose()


def get_database(request: Request) -> Database:
    database: Database = request.app.state.database
    return database


def get_db(request: Request) -> Iterator[Session]:
    session = get_database(request).session()
    try:
        yield session
    finally:
        session.close()
