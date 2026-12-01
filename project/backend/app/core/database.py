import logging
from sqlalchemy import event, inspect, text
from sqlmodel import SQLModel, create_engine, Session
from .settings import get_settings

logger = logging.getLogger(__name__)

settings = get_settings()

# Build connection URL
if settings.database_url:
    # Use provided database URL (SQLite for development/tests, or any SQLAlchemy URL)
    DATABASE_URL = settings.database_url
else:
    # Use MySQL configuration from settings
    DATABASE_URL = f"mysql+pymysql://{settings.mysql_user}:{settings.mysql_password}@{settings.mysql_host}:{settings.mysql_port}/{settings.mysql_database}"

is_sqlite = DATABASE_URL.startswith("sqlite")

# Create engine
engine = create_engine(
    DATABASE_URL,
    echo=settings.db_echo,
    pool_pre_ping=True,  # Verify connections before use
    pool_recycle=300,    # Recycle connections every 5 minutes
    connect_args={"check_same_thread": False} if is_sqlite else {},
)

if is_sqlite:
    @event.listens_for(engine, "connect")
    def _enable_sqlite_foreign_keys(dbapi_connection, _):
        # SQLite ignores foreign keys unless explicitly enabled per connection
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


# Columns added after the first release: create_all does not alter existing tables,
# so they are added here when missing (table, column, DDL type, MySQL foreign key)
COLUMN_UPGRADES = [
    ("projects", "client_id", "INTEGER NULL",
     "FOREIGN KEY (client_id) REFERENCES clients (id) ON DELETE SET NULL"),
]


# Unique indexes added after the first release (table, index name, columns). They are only
# created when the table has no duplicated rows: existing data is never deleted, and the app
# keeps checking before inserting, so a database with old duplicates keeps working as before.
UNIQUE_INDEX_UPGRADES = [
    ("project_members", "uq_project_members_project_user", ("project_id", "user_id")),
]


def _has_unique_index(inspector, table: str, name: str) -> bool:
    names = {i["name"] for i in inspector.get_indexes(table)}
    names |= {c["name"] for c in inspector.get_unique_constraints(table)}
    return name in names


def upgrade_schema() -> None:
    """Add missing nullable columns and unique indexes to tables created by older versions (idempotent)"""
    inspector = inspect(engine)
    tables = inspector.get_table_names()
    with engine.begin() as connection:
        for table, name, columns in UNIQUE_INDEX_UPGRADES:
            if table not in tables or _has_unique_index(inspector, table, name):
                continue
            column_list = ", ".join(columns)
            duplicated = connection.execute(text(
                f"SELECT 1 FROM {table} GROUP BY {column_list} HAVING COUNT(*) > 1 LIMIT 1"
            )).first()
            if duplicated:
                logger.warning(f"{table} has duplicated ({column_list}) rows: unique index {name} not created")
                continue
            connection.execute(text(f"CREATE UNIQUE INDEX {name} ON {table} ({column_list})"))
        for table, column, ddl, foreign_key in COLUMN_UPGRADES:
            if table not in tables:
                continue
            existing = {c["name"] for c in inspector.get_columns(table)}
            if column in existing:
                continue
            connection.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))
            if not is_sqlite and foreign_key:
                # SQLite cannot add constraints to an existing table; the app keeps it consistent
                connection.execute(text(f"ALTER TABLE {table} ADD {foreign_key}"))


def init_db() -> None:
    """Create all tables that do not exist yet and apply column upgrades"""
    from .. import models  # noqa: F401  (registers the tables in the metadata)
    SQLModel.metadata.create_all(engine)
    upgrade_schema()


def get_session():
    """Dependency to get database session"""
    with Session(engine) as session:
        yield session
