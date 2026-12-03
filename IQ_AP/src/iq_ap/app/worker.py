"""Non-blocking QThreadPool worker utilities with stale-job cancellation via job_id."""

from __future__ import annotations

import traceback
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal


class WorkerSignals(QObject):
    finished = Signal(int, object)
    error = Signal(int, str)


class FunctionWorker(QRunnable):
    """Executes an arbitrary callable on QThreadPool and reports (job_id, result)."""

    def __init__(
        self,
        job_id: int,
        signals: WorkerSignals,
        fn: Callable[..., Any],
        *args: Any,
        **kwargs: Any,
    ) -> None:
        super().__init__()
        self.setAutoDelete(False)
        self.job_id = job_id
        self.signals = signals
        self.fn = fn
        self.args = args
        self.kwargs = kwargs

    def run(self) -> None:
        try:
            result = self.fn(*self.args, **self.kwargs)
        except Exception as exc:  # noqa: BLE001
            tb = traceback.format_exc(limit=4)
            self.signals.error.emit(self.job_id, f"{exc}\n{tb}")
            return
        self.signals.finished.emit(self.job_id, result)


class AsyncTaskManager(QObject):
    """Tracks monotonically increasing job IDs per named channel to discard stale results."""

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._pool = QThreadPool.globalInstance()
        self._latest_job_id: dict[str, int] = {}
        self._in_flight: dict[tuple[str, int], tuple[FunctionWorker, WorkerSignals]] = {}

    def submit(
        self,
        channel: str,
        fn: Callable[..., Any],
        on_success: Callable[[Any], None],
        on_error: Callable[[str], None] | None = None,
        *args: Any,
        **kwargs: Any,
    ) -> int:
        job_id = self._latest_job_id.get(channel, 0) + 1
        self._latest_job_id[channel] = job_id

        signals = WorkerSignals(parent=self)
        worker = FunctionWorker(job_id, signals, fn, *args, **kwargs)
        key = (channel, job_id)
        self._in_flight[key] = (worker, signals)

        def _cleanup() -> None:
            pair = self._in_flight.pop(key, None)
            if pair is not None:
                pair[1].deleteLater()

        def _handle_done(done_id: int, payload: Any) -> None:
            _cleanup()
            if done_id != self._latest_job_id.get(channel):
                return
            on_success(payload)

        def _handle_err(err_id: int, message: str) -> None:
            _cleanup()
            if err_id != self._latest_job_id.get(channel):
                return
            if on_error is not None:
                on_error(message)

        signals.finished.connect(_handle_done)
        signals.error.connect(_handle_err)
        self._pool.start(worker)
        return job_id

    def wait_for_done(self, msecs: int = 5000) -> bool:
        return bool(self._pool.waitForDone(msecs))
