from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Lock
from time import sleep

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import sessionmaker

import app.db.session as db_session
from app.db.session import Database


def test_concurrent_first_access_initializes_one_engine_and_sessionmaker(monkeypatch) -> None:
    calls = 0
    sessionmaker_calls = 0
    calls_lock = Lock()
    start = Barrier(8)

    def create_test_engine(_url: str, **_kwargs: object) -> Engine:
        nonlocal calls
        with calls_lock:
            calls += 1
        sleep(0.01)
        return create_engine("sqlite:///:memory:")

    def create_test_sessionmaker(*, bind: Engine, expire_on_commit: bool):
        nonlocal sessionmaker_calls
        with calls_lock:
            sessionmaker_calls += 1
        sleep(0.01)
        return sessionmaker(bind=bind, expire_on_commit=expire_on_commit)

    monkeypatch.setattr(db_session, "create_engine", create_test_engine)
    monkeypatch.setattr(db_session, "sessionmaker", create_test_sessionmaker)
    database = Database("sqlite:///:memory:")

    def initialize(_: int):
        start.wait()
        session = database.session()
        return session, session.get_bind(), database.engine

    with ThreadPoolExecutor(max_workers=8) as executor:
        initialized = list(executor.map(initialize, range(8)))

    engine = initialized[0][1]
    for session, bound_engine, property_engine in initialized:
        assert bound_engine is engine
        assert property_engine is engine
        session.close()
    assert calls == 1
    assert sessionmaker_calls == 1
    database.dispose()
