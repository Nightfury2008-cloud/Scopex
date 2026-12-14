from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import select

from app.core import audit
from app.db.session import SessionLocal
from app.models import Run


def recover_stale_runs() -> int:
    """Mark runs interrupted by a process restart. Never leaves a run 'running' forever."""

    db = SessionLocal()
    try:
        stale = list(db.scalars(select(Run).where(Run.status.in_(["queued", "running"]))).all())
        if not stale:
            return 0
        now = datetime.now(UTC)
        for run in stale:
            run.status = "failed"
            run.error = "Run was interrupted by an application restart."
            run.finished_at = now
            audit.log_event(
                db,
                "run.recovered",
                assessment_id=run.assessment_id,
                target_ref=run.id,
                detail={"reason": run.error},
                commit=False,
            )
        db.commit()
        return len(stale)
    finally:
        db.close()
