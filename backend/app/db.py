"""Database engine, table creation and session dependency."""

from collections.abc import Iterator

from sqlalchemy import Engine, inspect, text
from sqlmodel import Session, SQLModel, create_engine

from app.config import get_settings

settings = get_settings()

# SQLite needs check_same_thread=False when FastAPI uses it across threads.
_connect_args = {"check_same_thread": False} if settings.DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(settings.DATABASE_URL, connect_args=_connect_args)

_REFUSE = "BEGIN SELECT RAISE(ABORT, 'the audit log is append only'); END"
# SQLite only. The third trigger stops INSERT OR REPLACE from overwriting a row.
_SQLITE_GUARDS = (
    f"CREATE TRIGGER IF NOT EXISTS auditlog_no_update BEFORE UPDATE ON auditlog {_REFUSE}",
    f"CREATE TRIGGER IF NOT EXISTS auditlog_no_delete BEFORE DELETE ON auditlog {_REFUSE}",
    "CREATE TRIGGER IF NOT EXISTS auditlog_no_replace BEFORE INSERT ON auditlog "
    f"WHEN EXISTS (SELECT 1 FROM auditlog WHERE id = NEW.id) {_REFUSE}",
    # One saved record per baby and visit day, even if two requests arrive together.
    "CREATE UNIQUE INDEX IF NOT EXISTS one_saved_visit ON visit (household_id, visit_day) "
    "WHERE status = 'saved'",
)


def _add_missing_columns(target: Engine) -> None:
    """Add columns that a table made by an older version lacks. Existing rows are kept.

    Only nullable columns can be added this way.
    """
    inspector = inspect(target)
    with target.begin() as connection:
        for table in SQLModel.metadata.sorted_tables:
            present = {column["name"] for column in inspector.get_columns(table.name)}
            for column in table.columns:
                if column.name not in present:
                    kind = column.type.compile(target.dialect)
                    connection.execute(text(f'ALTER TABLE "{table.name}" ADD COLUMN "{column.name}" {kind}'))


def create_db_and_tables(target: Engine = engine) -> None:
    """Create tables, add any missing columns, and protect the audit log."""
    import app.models  # noqa: F401  (registers the tables)

    SQLModel.metadata.create_all(target)
    _add_missing_columns(target)
    if target.dialect.name == "sqlite":
        with target.begin() as connection:
            for statement in _SQLITE_GUARDS:
                connection.execute(text(statement))


def get_session() -> Iterator[Session]:
    with Session(engine) as session:
        yield session
