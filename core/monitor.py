from PySide6.QtCore import QObject, QThread, Qt, Signal, Slot

from core.client import StationClient
from core.station_worker import StationWorker
from history.store import HistoryRecorder, HistoryStore


class Monitor(QObject):
    """Own one station thread. Reconfiguration waits for its predecessor to exit."""

    data = Signal(dict)
    observed = Signal(dict, float, float)
    status = Signal(str)
    result = Signal(int, str)
    error = Signal(str)
    stopped = Signal()

    def __init__(self, history: HistoryStore | None, settings):
        super().__init__()
        self.history, self.settings = history, settings
        self.thread: QThread | None = None
        self.worker: StationWorker | None = None
        self.recorder: HistoryRecorder | None = None
        self.device: tuple[str, str] | None = None
        self.pending: tuple[str, str] | None = None
        self.closing = False

    def configure(self, host: str, auth_key: str) -> None:
        self.device = host, auth_key
        self.reconnect()

    @Slot()
    def reconnect(self) -> None:
        if self.device and not self.closing:
            self.pending = self.device
            if self.worker is None:
                self._start_pending()
            else:
                self.worker.stop()

    def pause(self) -> None:
        self.pending = None
        if self.worker:
            self.worker.stop()
        else:
            self.stopped.emit()

    def _start_pending(self) -> None:
        if not self.pending or self.closing:
            return
        host, key = self.pending
        self.pending = None
        self.recorder = HistoryRecorder(self.history) if self.history else None
        self.update_history_policy()
        worker = StationWorker(StationClient(host, key), self.recorder)
        thread = QThread(self)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.finished.connect(thread.quit, Qt.ConnectionType.DirectConnection)
        thread.finished.connect(worker.deleteLater)
        thread.finished.connect(self._done)
        worker.data_updated.connect(self.data)
        worker.telemetry_observed.connect(self.observed)
        worker.status_changed.connect(self.status)
        worker.output_result.connect(self.result)
        worker.error.connect(self.error)
        self.worker, self.thread = worker, thread
        thread.start()

    def update_history_policy(self) -> None:
        if self.recorder:
            self.recorder.policy = (
                max(10, min(60, self.settings.value("storage/interval", 30, int))),
                max(0, self.settings.value("storage/retention", 0, int)),
            )

    @Slot()
    def _done(self) -> None:
        thread, self.thread = self.thread, None
        self.worker = None
        self.recorder = None
        if thread is not None:
            thread.deleteLater()
        if self.pending and not self.closing:
            self._start_pending()
        else:
            self.stopped.emit()

    @Slot(object)
    def request_output(self, request) -> None:
        if self.worker and not self.closing and not self.pending:
            self.worker.request_output(request)
        else:
            self.result.emit(request.request_id, "The station is reconnecting.")

    def shutdown(self) -> None:
        self.closing = True
        self.pending = None
        if self.worker:
            self.worker.stop()
        if self.thread:
            self.thread.quit()
            self.thread.wait()
