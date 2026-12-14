from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Protocol

from app.config import Settings


@dataclass
class FindingDraft:
    title: str
    category: str
    severity: str
    confidence: str
    classification: str
    description: str
    remediation: str
    target: str
    dedupe_key: str


@dataclass
class CheckOutcome:
    status: str
    summary: str
    raw: dict[str, Any] = field(default_factory=dict)
    findings: list[FindingDraft] = field(default_factory=list)
    error: str = ""


@dataclass
class CheckContext:
    assessment_id: str
    target: str
    params: dict[str, Any]
    settings: Settings
    is_cancelled: Callable[[], bool]
    is_in_scope: Callable[[str], bool]
    resolve_scope: Callable[[str], Any]
    audit_event: Callable[[str, dict[str, Any]], None] | None = None

    def cancelled(self) -> bool:
        return self.is_cancelled()


class Check(Protocol):
    id: str
    name: str
    category: str
    description: str
    target_kinds: tuple[str, ...]
    network_access: bool

    async def run(self, ctx: CheckContext) -> CheckOutcome: ...
