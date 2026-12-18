"""CLI entry point for scheduled jobs: python -m scripts.run_jobs overdue"""

from app.db.database import SessionLocal
from app.services.job_service import run_daily_overdue_job


def run_overdue() -> dict:
    """Run the daily overdue job against the configured database."""
    db = SessionLocal()
    try:
        return run_daily_overdue_job(db)
    finally:
        db.close()


if __name__ == "__main__":
    print(run_overdue())
