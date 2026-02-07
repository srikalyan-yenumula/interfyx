"""Database connection and session management."""
import logging
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy.exc import SQLAlchemyError
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from alembic.config import Config
from app.config import get_settings
from app.core.exceptions import StartupError

logger = logging.getLogger(__name__)
settings = get_settings()

# Create SQLAlchemy engine
normalized_db_url = settings.database_url.replace("postgres://", "postgresql://", 1)
engine_kwargs = {
    "pool_pre_ping": True,
    "pool_recycle": 1800,
}

# SQLite doesn't support pooled options the same way as Postgres.
if not normalized_db_url.startswith("sqlite"):
    parsed_db_url = make_url(normalized_db_url)
    db_host = (parsed_db_url.host or "").lower()
    is_neon_pooler = "pooler." in db_host and db_host.endswith("neon.tech")

    engine_kwargs["pool_size"] = settings.sqlalchemy_pool_size
    engine_kwargs["max_overflow"] = settings.sqlalchemy_max_overflow
    engine_kwargs["pool_timeout"] = settings.sqlalchemy_pool_timeout
    connect_args = {
        "connect_timeout": 10,
        "application_name": "campus-interview-platform",
    }
    # Neon pooler rejects startup "options". Keep compatibility automatically.
    if not is_neon_pooler:
        connect_args["options"] = (
            f"-c statement_timeout={settings.db_statement_timeout_ms} "
            "-c idle_in_transaction_session_timeout=60000"
        )
    engine_kwargs["connect_args"] = connect_args
else:
    engine_kwargs["connect_args"] = {"check_same_thread": False}

engine = create_engine(normalized_db_url, **engine_kwargs)

# Session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base class for models
Base = declarative_base()


def check_db_state(engine_instance):
    """
    Verify database state and migration synchronization.
    
    RAISES:
        StartupError: If DB is unreachable, uninitialized, or out of sync.
    """
    # 1. Check Connectivity
    try:
        with engine_instance.connect() as connection:
            connection.execute(text("SELECT 1"))
    except Exception as e:
        logger.critical(f"Database connection failed: {e}")
        raise StartupError(f"Database unavailable: {e}")

    # 2. Check Migrations
    try:
        # Load Alembic Config
        alembic_cfg = Config("alembic.ini")
        script = ScriptDirectory.from_config(alembic_cfg)
        
        with engine_instance.connect() as connection:
            context = MigrationContext.configure(connection)
            
            # Check if alembic_version table exists (implicitly checks if initialized)
            current_rev = context.get_current_revision()
            head_rev = script.get_current_head()

            logger.info(f"Checking migrations - DB: {current_rev}, Head: {head_rev}")

            if current_rev is None:
                # Table missing or empty -> Critical Error
                raise StartupError(
                    "Database is not initialized (alembic_version missing or empty). "
                    "Run 'alembic upgrade head' to initialize."
                )

            if current_rev != head_rev:
                # Mismatch -> Critical Error
                raise StartupError(
                    f"Migration Mismatch! DB Revision: {current_rev}, Code HEAD: {head_rev}. "
                    "Run 'alembic upgrade head' to sync."
                )
                
            logger.info("Database migration state verified: SYNCED")
            
    except StartupError:
        raise
    except Exception as e:
        logger.critical(f"Failed to verify migration state: {e}")
        raise StartupError(f"Migration check failed: {e}")


def get_db():
    """Dependency to get database session with strict cleanup."""
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
