from __future__ import annotations

import hashlib
import json
from datetime import UTC
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AuditEvent, new_id, utcnow


def _timestamp(value) -> str:
    if value.tzinfo is not None:
        value = value.astimezone(UTC).replace(tzinfo=None)
    return value.isoformat(timespec="microseconds")


def _event_hash(event: AuditEvent) -> str:
    payload = {
        "id": event.id,
        "timestamp": _timestamp(event.timestamp),
        "actor": event.actor,
        "action": event.action,
        "assessment_id": event.assessment_id,
        "target_ref": event.target_ref,
        "detail_json": event.detail_json,
        "prev_hash": event.prev_hash,
        "is_demo": event.is_demo,
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def log_event(
    db: Session,
    action: str,
    *,
    assessment_id: str | None = None,
    target_ref: str = "",
    detail: dict[str, Any] | None = None,
    is_demo: bool = False,
    actor: str = "local-operator",
    commit: bool = True,
) -> AuditEvent:
    pending = [obj for obj in db.new if isinstance(obj, AuditEvent) and obj.event_hash]
    previous = pending[-1] if pending else None
    if previous is None:
        previous = db.scalars(
            select(AuditEvent)
            .where(AuditEvent.event_hash != "")
            .order_by(AuditEvent.timestamp.desc(), AuditEvent.id.desc())
            .limit(1)
        ).first()
    detail_json = json.dumps(detail or {}, default=str, sort_keys=True)
    event = AuditEvent(
        id=new_id(),
        timestamp=utcnow(),
        action=action,
        assessment_id=assessment_id,
        target_ref=target_ref[:500],
        detail_json=detail_json,
        prev_hash=previous.event_hash if previous else "",
        is_demo=is_demo,
        actor=actor,
    )
    event.event_hash = _event_hash(event)
    db.add(event)
    if commit:
        db.commit()
    return event


def verify_chain(db: Session) -> tuple[bool, int, str, str | None]:
    events = list(
        db.scalars(
            select(AuditEvent).order_by(AuditEvent.timestamp.asc(), AuditEvent.id.asc())
        ).all()
    )
    previous_hash = ""
    checked = 0
    for event in events:
        if not event.event_hash:
            continue
        if event.prev_hash != previous_hash:
            return (
                False,
                checked,
                "Audit hash chain is broken: previous hash does not match.",
                event.id,
            )
        if _event_hash(event) != event.event_hash:
            return (
                False,
                checked,
                "Audit event content does not match its recorded hash.",
                event.id,
            )
        previous_hash = event.event_hash
        checked += 1
    return True, checked, "Audit hash chain verified.", None
