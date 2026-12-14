from __future__ import annotations

import asyncio
import contextlib
import json
import threading
import time
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select

from app.config import settings
from app.core import audit
from app.core.scope import ScopeError, evaluate_scope, parse_target
from app.core.stop import stop_controller
from app.db.session import SessionLocal
from app.evidence.store import create_json_evidence
from app.findings.derive import persist_findings
from app.models import Assessment, Authorization, CheckResult, Run
from app.runner.base import CheckContext, CheckOutcome, FindingDraft
from app.runner.registry import get_check


class RunnerEngine:
    def __init__(self) -> None:
        self._tasks: dict[str, asyncio.Task] = {}
        self._run_events: dict[str, threading.Event] = {}
        self._known_targets: dict[str, list[str]] = {}
        self._lock = threading.Lock()

    def is_active(self, run_id: str) -> bool:
        task = self._tasks.get(run_id)
        return task is not None and not task.done()

    def active_run_ids(self) -> list[str]:
        return [run_id for run_id in list(self._tasks) if self.is_active(run_id)]

    def stop_all(self) -> int:
        stop_controller.engage()
        with self._lock:
            events = list(self._run_events.values())
        for event in events:
            event.set()
        return len(events)

    def clear_stop(self) -> None:
        stop_controller.clear()

    def cancel_run(self, run_id: str) -> bool:
        with self._lock:
            event = self._run_events.get(run_id)
        if event is None:
            return False
        event.set()
        return True

    def launch(self, run_id: str, targets: list[str]) -> None:
        if self.is_active(run_id):
            return
        with self._lock:
            self._known_targets[run_id] = list(targets)
            event = threading.Event()
            self._run_events[run_id] = event
            task = asyncio.create_task(self._execute(run_id, event))
            self._tasks[run_id] = task
        task.add_done_callback(lambda _t: self._cleanup(run_id))

    def _cleanup(self, run_id: str) -> None:
        with self._lock:
            self._run_events.pop(run_id, None)
            self._known_targets.pop(run_id, None)
            self._tasks.pop(run_id, None)

    async def _execute(self, run_id: str, cancel_event: threading.Event) -> None:
        db = SessionLocal()
        try:
            run = db.get(Run, run_id)
            if run is None:
                return
            assessment = db.get(Assessment, run.assessment_id)
            authorization = db.scalars(
                select(Authorization).where(Authorization.assessment_id == run.assessment_id)
            ).first()
            if assessment is None or authorization is None:
                run.status = "failed"
                run.error = "Assessment is not authorized."
                run.finished_at = datetime.now(UTC)
                db.commit()
                return

            run.status = "running"
            run.started_at = datetime.now(UTC)
            db.commit()

            config: dict[str, Any] = json.loads(run.config_json or "{}")
            check_ids: list[str] = config.get("checks", [])
            targets: list[str] = config.get("targets", [])
            params: dict[str, Any] = config.get("params", {})
            is_demo = assessment.is_demo
            rules = list(assessment.scope_rules)
            allow_private = settings.allow_private_targets_by_default
            allow_loopback = settings.allow_loopback_targets_by_default

            def resolve_target(value: str):
                return evaluate_scope(
                    rules,
                    value,
                    allow_private_default=allow_private,
                    allow_loopback_default=allow_loopback,
                )

            def in_scope(url: str) -> bool:
                return resolve_target(url).in_scope

            def audit_event(action: str, detail: dict[str, Any]) -> None:
                self._audit(action, run.assessment_id, run_id, detail, is_demo)

            executions: list[tuple[Any, str]] = []
            for check_id in check_ids:
                try:
                    check = get_check(check_id)
                except Exception:
                    continue
                if "local" in check.target_kinds:
                    executions.append((check, "local"))
                else:
                    for target in targets:
                        try:
                            kind = "url" if parse_target(target).is_url else "host"
                        except ScopeError:
                            continue
                        if kind in check.target_kinds:
                            executions.append((check, target))

            semaphore = asyncio.Semaphore(settings.max_concurrency)
            audit.log_event(
                db,
                "run.started",
                assessment_id=run.assessment_id,
                target_ref=run_id,
                detail={"checks": check_ids, "targets": targets},
                is_demo=is_demo,
                commit=False,
            )
            db.commit()

            async def _run_one(check, target: str) -> None:
                async with semaphore:
                    if cancel_event.is_set() or stop_controller.engaged:
                        return
                    if target != "local":
                        try:
                            decision = resolve_target(target)
                        except Exception as exc:
                            self._record_error(run_id, check, target, "refused", str(exc))
                            return
                        if not decision.in_scope:
                            self._record_result(
                                run_id=run_id,
                                check=check,
                                target=target,
                                status="refused",
                                summary=decision.reason,
                                error=decision.reason,
                                duration_ms=0,
                            )
                            self._audit(
                                "run.scope_refused",
                                run.assessment_id,
                                target,
                                {"check": check.id, "reason": decision.reason},
                                is_demo,
                            )
                            return

                    def is_cancelled() -> bool:
                        return cancel_event.is_set() or stop_controller.engaged

                    ctx = CheckContext(
                        assessment_id=run.assessment_id,
                        target=target,
                        params=params,
                        settings=settings,
                        is_cancelled=is_cancelled,
                        is_in_scope=in_scope,
                        resolve_scope=resolve_target,
                        audit_event=audit_event,
                    )
                    started = time.monotonic()
                    try:
                        outcome = await asyncio.wait_for(
                            check.run(ctx), timeout=settings.check_timeout_seconds
                        )
                    except TimeoutError:
                        self._record_error(
                            run_id, check, target, "timeout", "Check exceeded timeout"
                        )
                        return
                    except asyncio.CancelledError:
                        self._record_error(run_id, check, target, "stopped", "Run stopped")
                        return
                    except PermissionError as exc:
                        self._record_error(run_id, check, target, "refused", str(exc))
                        return
                    except Exception as exc:  # noqa: BLE001 - isolate check failures
                        self._record_error(run_id, check, target, "error", str(exc))
                        return
                    duration_ms = int((time.monotonic() - started) * 1000)
                    try:
                        self._persist_outcome(
                            run, check, target, outcome, duration_ms, is_demo=is_demo
                        )
                    except Exception as exc:  # noqa: BLE001 - persist failure must not kill the run
                        self._record_error(
                            run_id, check, target, "error", f"Could not persist result: {exc}"
                        )

            with contextlib.suppress(asyncio.CancelledError):
                await asyncio.gather(*[_run_one(check, target) for check, target in executions])

            stopped = cancel_event.is_set() or stop_controller.engaged
            run.status = "stopped" if stopped else "completed"
            run.finished_at = datetime.now(UTC)
            db.commit()
            audit.log_event(
                db,
                "run.stopped" if stopped else "run.completed",
                assessment_id=run.assessment_id,
                target_ref=run_id,
                is_demo=is_demo,
            )
        except Exception as exc:  # noqa: BLE001 - final safety net; never leave a running row
            db.rollback()
            run = db.get(Run, run_id)
            if run is not None and run.status in {"queued", "running"}:
                run.status = "failed"
                run.error = f"Run failed: {exc}"[:4000]
                run.finished_at = datetime.now(UTC)
                audit.log_event(
                    db,
                    "run.failed",
                    assessment_id=run.assessment_id,
                    target_ref=run_id,
                    detail={"error": str(exc)[:1000]},
                    is_demo=run.assessment.is_demo if run.assessment else False,
                    commit=False,
                )
                db.commit()
        finally:
            db.close()

    def _audit(
        self,
        action: str,
        assessment_id: str,
        target_ref: str,
        detail: dict[str, Any],
        is_demo: bool,
    ) -> None:
        db = SessionLocal()
        try:
            audit.log_event(
                db,
                action,
                assessment_id=assessment_id,
                target_ref=target_ref,
                detail=detail,
                is_demo=is_demo,
            )
        finally:
            db.close()

    def _record_error(self, run_id: str, check, target: str, status: str, message: str) -> None:
        self._record_result(
            run_id=run_id,
            check=check,
            target=target,
            status=status,
            summary=message,
            error=message,
            duration_ms=0,
        )

    def _record_result(
        self,
        *,
        run_id: str,
        check,
        target: str,
        status: str,
        summary: str,
        error: str,
        duration_ms: int,
    ) -> None:
        db = SessionLocal()
        try:
            result = CheckResult(
                run_id=run_id,
                check_id=check.id,
                check_name=check.name,
                target=target,
                status=status,
                summary=summary[:4000],
                error=error[:4000],
                duration_ms=duration_ms,
            )
            db.add(result)
            db.commit()
        finally:
            db.close()

    def _persist_outcome(
        self,
        run: Run,
        check,
        target: str,
        outcome: CheckOutcome,
        duration_ms: int,
        *,
        is_demo: bool,
    ) -> None:
        db = SessionLocal()
        try:
            evidence = create_json_evidence(
                db,
                assessment_id=run.assessment_id,
                kind="check",
                origin="check",
                source=check.id,
                summary=outcome.summary,
                content={
                    "check_id": check.id,
                    "check_name": check.name,
                    "category": check.category,
                    "target": target,
                    "status": outcome.status,
                    "summary": outcome.summary,
                    "error": outcome.error,
                    "observation": outcome.raw,
                    "observed_at": datetime.now(UTC).isoformat(),
                },
                target=target,
                check_id=check.id,
                run_id=run.id,
                metadata={"check_id": check.id, "category": check.category},
                is_demo=is_demo,
            )
            drafts: list[FindingDraft] = outcome.findings
            created, _skipped = persist_findings(
                db,
                assessment_id=run.assessment_id,
                drafts=drafts,
                evidence=evidence,
                is_demo=is_demo,
            )
            result = CheckResult(
                run_id=run.id,
                check_id=check.id,
                check_name=check.name,
                target=target,
                status=outcome.status,
                summary=outcome.summary[:4000],
                error=outcome.error[:4000],
                evidence_id=evidence.id,
                duration_ms=duration_ms,
            )
            db.add(result)
            audit.log_event(
                db,
                "evidence.created",
                assessment_id=run.assessment_id,
                target_ref=evidence.id,
                detail={"check": check.id, "findings_created": created},
                is_demo=is_demo,
                commit=False,
            )
            db.commit()
        finally:
            db.close()


runner_engine = RunnerEngine()
