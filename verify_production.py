"""
Verification script for production readiness.

Run this script in the CI/CD pipeline or before starting the application
to ensure the environment and database are in a correct state.

Checks:
1. Environment Variables (Critical ones)
2. logging configuration (Implicit check)
3. Database Connectivity
4. Alembic Migration State (Strict Head Match)

Output:
- JSON summary to stdout
- Exit code 0 on Success
- Exit code 1 on Failure
"""
import sys
import json
import logging
from pathlib import Path
from sqlalchemy import create_engine, text
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from alembic.config import Config
from app.config import get_settings

# Configure silent logging for the check itself, results go to stdout
logging.basicConfig(level=logging.ERROR)

def verify():
    results = {
        "status": "failed",
        "checks": {
            "env": "unknown",
            "db_connection": "unknown",
            "migrations": "unknown",
            "frontend_assets": "unknown"
        },
        "details": []
    }
    
    try:
        # 1. Check Env
        try:
            settings = get_settings()
            results["checks"]["env"] = "passed"
        except Exception as e:
            results["checks"]["env"] = "failed"
            results["details"].append(f"Env validation failed: {e}")
            raise

        # 2. Check DB Connection
        # Handle 'postgres://' from some providers (Render/Neon) for SQLAlchemy
        db_url = settings.database_url.replace("postgres://", "postgresql://", 1)
        engine = create_engine(db_url)
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            results["checks"]["db_connection"] = "passed"
        except Exception as e:
            results["checks"]["db_connection"] = "failed"
            results["details"].append(f"DB connection failed: {e}")
            raise

        # 3. Check Migrations
        try:
            alembic_cfg = Config("alembic.ini")
            script = ScriptDirectory.from_config(alembic_cfg)
            
            with engine.connect() as connection:
                context = MigrationContext.configure(connection)
                current_rev = context.get_current_revision()
                head_rev = script.get_current_head()
                
                if current_rev != head_rev:
                    results["checks"]["migrations"] = "failed"
                    results["details"].append(f"Migration mismatch: DB={current_rev}, Head={head_rev}")
                    raise Exception("Migration mismatch")
                
                results["checks"]["migrations"] = "passed"
        except Exception as e:
            if results["checks"]["migrations"] == "unknown":
                results["checks"]["migrations"] = "failed"
                results["details"].append(f"Migration check error: {e}")
            raise

        # 4. Check frontend build artifact
        try:
            css_artifact = Path("static/css/tailwind-built.css")
            if not css_artifact.exists() or css_artifact.stat().st_size == 0:
                raise Exception("Missing or empty static/css/tailwind-built.css")
            results["checks"]["frontend_assets"] = "passed"
        except Exception as e:
            results["checks"]["frontend_assets"] = "failed"
            results["details"].append(f"Frontend asset check failed: {e}")
            raise

        # Success
        results["status"] = "success"
        print(json.dumps(results, indent=2))
        sys.exit(0)

    except Exception:
        print(json.dumps(results, indent=2))
        sys.exit(1)

if __name__ == "__main__":
    verify()
