"""Фабрика сессий SQLAlchemy и зависимость для FastAPI. SQLite в режиме WAL."""
from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from .models import Base


def _enable_wal(dbapi_conn, _conn_record) -> None:
    cursor = dbapi_conn.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def make_engine(db_path: str) -> Engine:
    """Создать engine для SQLite.

    Для `:memory:` используем StaticPool, чтобы все сессии делили одно соединение
    (иначе in-memory БД были бы изолированы — нужно для тестов и однопроцессного app).
    """
    if db_path != ":memory:":
        Path(db_path).expanduser().parent.mkdir(parents=True, exist_ok=True)
        url = f"sqlite:///{Path(db_path).expanduser()}"
        engine = create_engine(url, future=True)
        event.listen(engine, "connect", _enable_wal)
        return engine

    return create_engine(
        "sqlite://",
        future=True,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )


def init_db(engine: Engine) -> None:
    Base.metadata.create_all(engine)


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False, future=True)


class Database:
    """Держит engine + фабрику сессий; источник зависимости для FastAPI."""

    def __init__(self, db_path: str, create: bool = True) -> None:
        self.engine = make_engine(db_path)
        self.session_factory = make_session_factory(self.engine)
        if create:
            init_db(self.engine)

    def session(self) -> Session:
        return self.session_factory()

    def get_session(self) -> Iterator[Session]:
        """FastAPI dependency: yield-сессия с гарантированным закрытием."""
        session = self.session_factory()
        try:
            yield session
        finally:
            session.close()
