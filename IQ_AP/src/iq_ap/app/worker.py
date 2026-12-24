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
        should_run: Callable[[], bool] | None = None,
        *args: Any,
        **kwargs: Any,
    ) -> None:
        super().__init__()
        self.setAutoDelete(False)
        self.job_id = job_id
        self.signals = signals
        self.fn = fn
        self._should_run = should_run
        self.args = args
        self.kwargs = kwargs

    def run(self) -> None:
        try:
            if self._should_run is not None and not self._should_run():
                self.signals.finished.emit(self.job_id, None)
                return
            try:
                result = self.fn(*self.args, **self.kwargs)
            except Exception as exc:  # noqa: BLE001
                tb = traceback.format_exc(limit=4)
                self.signals.error.emit(self.job_id, f"{exc}\n{tb}")
                return
            self.signals.finished.emit(self.job_id, result)
        finally:
            # Release captured closures/ImageBuffers immediately after worker finishes
            self.fn = None  # type: ignore[assignment]
            self._should_run = None
            self.args = ()
            self.kwargs = {}


class AsyncTaskManager(QObject):
    """Tracks monotonically increasing job IDs per named channel to discard stale results."""

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._pool = QThreadPool.globalInstance()
        self._channel_pools: dict[str, QThreadPool] = {}
        self._latest_job_id: dict[str, int] = {}
        self._in_flight: dict[tuple[str, int], tuple[FunctionWorker, WorkerSignals]] = {}

    def _pool_for_channel(self, channel: str, serialize: bool) -> QThreadPool:
        if not serialize:
            return self._pool
        pool = self._channel_pools.get(channel)
        if pool is None:
            pool = QThreadPool(self)
            pool.setMaxThreadCount(1)
            self._channel_pools[channel] = pool
        return pool

    def submit(
        self,
        channel: str,
        fn: Callable[..., Any],
        on_success: Callable[[Any], None],
        on_error: Callable[[str], None] | None = None,
        *args: Any,
        serialize: bool = False,
        **kwargs: Any,
    ) -> int:
        job_id = self._latest_job_id.get(channel, 0) + 1
        self._latest_job_id[channel] = job_id

        signals = WorkerSignals(parent=self)
        worker = FunctionWorker(
            job_id,
            signals,
            fn,
            lambda: self._latest_job_id.get(channel) == job_id,
            *args,
            **kwargs,
        )
        key = (channel, job_id)
        self._in_flight[key] = (worker, signals)

        def _cleanup() -> None:
            pair = self._in_flight.pop(key, None)
            if pair is not None:
                sig = pair[1]
                try:
                    sig.finished.disconnect(_handle_done)
                except RuntimeError:
                    pass
                try:
                    sig.error.disconnect(_handle_err)
                except RuntimeError:
                    pass
                sig.deleteLater()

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
        self._pool_for_channel(channel, serialize).start(worker)
        return job_id

    def wait_for_done(self, msecs: int = 5000) -> bool:
        ok = bool(self._pool.waitForDone(msecs))
        for pool in self._channel_pools.values():
            ok = bool(pool.waitForDone(msecs)) and ok
        return ok
