from __future__ import annotations

import threading


class StopController:
    """Global stop mechanism. Cooperative cancellation checked at I/O boundaries."""

    def __init__(self) -> None:
        self._engaged = threading.Event()
        self._lock = threading.Lock()
        self._cancel_handlers: dict[str, list] = {}

    @property
    def engaged(self) -> bool:
        return self._engaged.is_set()

    def engage(self) -> None:
        self._engaged.set()

    def clear(self) -> None:
        self._engaged.clear()

    def register(self, run_id: str, handler) -> None:
        with self._lock:
            self._cancel_handlers.setdefault(run_id, []).append(handler)

    def unregister(self, run_id: str) -> None:
        with self._lock:
            self._cancel_handlers.pop(run_id, None)

    def is_cancelled(self, run_id: str) -> bool:
        if self._engaged.is_set():
            return True
        with self._lock:
            handlers = self._cancel_handlers.get(run_id, [])
        return any(h() for h in handlers)

    def cancel_run(self, run_id: str) -> None:
        with self._lock:
            handlers = self._cancel_handlers.get(run_id, [])
        for handler in handlers:
            handler.cancel() if hasattr(handler, "cancel") else handler()


stop_controller = StopController()
