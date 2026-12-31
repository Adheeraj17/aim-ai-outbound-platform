"""SQLAlchemy engine and session management supporting TiDB MySQL (SSL), PostgreSQL, and SQLite."""
import ssl
from typing import Generator
from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker, Session
from sqlalchemy.pool import StaticPool

from database.config import get_settings


class Base(DeclarativeBase):
    pass


def _resolve_db_url_and_connect_args(database_url: str | None = None):
    settings = get_settings()
    raw_url = database_url or settings.MYSQL_URL or settings.DATABASE_URL
    connect_args = {}

    # Support mysql:// or mysql+pymysql:// (e.g., TiDB Cloud Serverless Free Tier with SSL)
    if raw_url.startswith("mysql://"):
        raw_url = raw_url.replace("mysql://", "mysql+pymysql://", 1)
    if raw_url.startswith("postgres://"):
        raw_url = raw_url.replace("postgres://", "postgresql+psycopg2://", 1)

    if raw_url.startswith("mysql+pymysql://") and settings.MYSQL_SSL_REQUIRED:
        ctx = ssl.create_default_context()
        connect_args["ssl"] = ctx

    return raw_url, connect_args


def build_engine(database_url: str | None = None):
    url, connect_args = _resolve_db_url_and_connect_args(database_url)
    kwargs = {"future": True, "pool_pre_ping": True}

    if url.startswith("sqlite"):
        connect_args = {"check_same_thread": False}
        if ":memory:" in url:
            kwargs["poolclass"] = StaticPool

    engine = create_engine(url, connect_args=connect_args, **kwargs)

    if url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def _enable_sqlite_fks(dbapi_conn, _connection_record):
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


engine = build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, class_=Session)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db(target_engine=None) -> None:
    """Create all tables if they do not already exist."""
    import database.models  # noqa: F401
    Base.metadata.create_all(bind=target_engine or engine)
