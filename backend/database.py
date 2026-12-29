from sqlalchemy import create_engine, event
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy.pool import StaticPool
from .config import settings

# SQLite configuration with proper timeout and pooling
if "sqlite" in settings.database_url:
    engine = create_engine(
        settings.database_url,
        connect_args={
            "check_same_thread": False,
            "timeout": 30  # 30 second timeout for database locks
        },
        poolclass=StaticPool,  # Use static pool for SQLite
        echo=False
    )

    # Enable WAL mode for better concurrency
    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_conn, connection_record):
        try:
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=NORMAL")
            cursor.close()
        except Exception:
            pass  # Ignore pragma errors
else:
    engine = create_engine(
        settings.database_url,
        echo=False
    )

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    Base.metadata.create_all(bind=engine)
    _add_missing_columns()


def _add_missing_columns():
    """create_all does not add columns to existing tables; add the newer ones in place."""
    from sqlalchemy import inspect, text
    inspector = inspect(engine)
    if "calculations" not in inspector.get_table_names():
        return
    existing = {col["name"] for col in inspector.get_columns("calculations")}
    if "plain_summary" not in existing:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE calculations ADD COLUMN plain_summary JSON"))
