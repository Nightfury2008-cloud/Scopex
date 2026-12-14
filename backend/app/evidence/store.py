from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Evidence


class EvidenceIntegrityError(Exception):
    pass


def _blob_path(sha256: str) -> Path:
    return settings.evidence_dir / "blobs" / sha256[:2] / sha256


def _within(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except (ValueError, OSError):
        return False


def safe_artifact_path(path: str) -> Path:
    candidate = Path(path)
    if not _within(candidate, settings.data_dir):
        raise EvidenceIntegrityError("Artifact path is outside the SCOPEX data directory.")
    return candidate


def store_blob(content: bytes) -> tuple[str, str, int]:
    sha256 = hashlib.sha256(content).hexdigest()
    path = _blob_path(sha256)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(content)
        tmp.replace(path)
    return sha256, str(path), len(content)


def read_blob(path: str) -> bytes:
    return safe_artifact_path(path).read_bytes()


def verify_blob(sha256: str, path: str | None = None) -> tuple[bool, str, str]:
    try:
        target = safe_artifact_path(path) if path else _blob_path(sha256)
    except EvidenceIntegrityError as exc:
        return False, "", str(exc)
    if not target.exists():
        return False, "", "Blob file is missing"
    actual = hashlib.sha256(target.read_bytes()).hexdigest()
    if actual != sha256:
        return False, actual, f"Hash mismatch: expected {sha256}, got {actual}"
    return True, actual, "Hash verified"


def create_evidence(
    db: Session,
    *,
    assessment_id: str,
    kind: str,
    origin: str,
    source: str,
    summary: str,
    content: bytes,
    content_type: str = "application/json",
    target: str = "",
    check_id: str | None = None,
    run_id: str | None = None,
    metadata: dict[str, Any] | None = None,
    is_demo: bool = False,
) -> Evidence:
    sha256, path, size = store_blob(content)
    evidence = Evidence(
        assessment_id=assessment_id,
        run_id=run_id,
        check_id=check_id,
        kind=kind,
        origin=origin,
        source=source,
        target=target,
        summary=summary[:4000],
        sha256=sha256,
        size=size,
        storage_path=path,
        content_type=content_type,
        verification_status="unverified",
        metadata_json=json.dumps(metadata or {}, default=str, sort_keys=True),
        is_demo=is_demo,
    )
    db.add(evidence)
    db.flush()
    return evidence


def create_json_evidence(db: Session, *, content: Any, **kwargs) -> Evidence:
    payload = json.dumps(content, indent=2, default=str, sort_keys=True).encode("utf-8")
    return create_evidence(db, content=payload, content_type="application/json", **kwargs)


def find_orphan_blobs(db: Session) -> list[str]:
    referenced = {
        Path(path).resolve() for path in db.scalars(select(Evidence.storage_path)).all() if path
    }
    blobs_dir = settings.evidence_dir / "blobs"
    if not blobs_dir.is_dir():
        return []
    orphans: list[str] = []
    for path in blobs_dir.rglob("*"):
        if path.is_file() and path.suffix != ".tmp" and path.resolve() not in referenced:
            orphans.append(str(path))
    return sorted(orphans)


def prune_orphan_blobs(db: Session) -> int:
    removed = 0
    blobs_dir = settings.evidence_dir / "blobs"
    for raw in find_orphan_blobs(db):
        path = Path(raw)
        if not _within(path, blobs_dir):
            continue
        try:
            path.unlink()
            removed += 1
        except OSError:
            continue
    return removed
