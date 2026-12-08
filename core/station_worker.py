import sqlite3

from PySide6.QtCore import QObject, Signal, Slot

from core.client import StationClient
from core.output_control import OutputRequest
from history.store import HistoryRecorder

class StationWorker(QObject):
    data_updated = Signal(dict)
    status_changed = Signal(str)
    telemetry_observed = Signal(dict, float, float)
    output_result = Signal(int, str)
    error = Signal(str)
    finished = Signal()

    def __init__(self, client: StationClient, history: HistoryRecorder | None = None):
        super().__init__()

        self._client = client
        self._history = history
        self._history_error = False

    @Slot()
    def run(self) -> None:
        try:
            self._client.run(
                on_data=self.data_updated.emit,
                on_status=self._status,
                on_report=self._report,
                on_output_result=self.output_result.emit,
            )
        except Exception as e:
            self.error.emit(str(e))
        finally:
            self.finished.emit()

    def _status(self, status: str) -> None:
        if status == "connecting" and self._history is not None:
            self._history.reset()
        self.status_changed.emit(status)

    def _report(self, fields: dict[str, object], observed_at: float, unix: float) -> None:
        self.telemetry_observed.emit(fields, observed_at, unix)
        if self._history is not None:
            try:
                self._history.observe(fields, observed_at, unix)
            except (OSError, sqlite3.Error):
                if not self._history_error:
                    self.error.emit("Could not save local telemetry history.")
                self._history_error = True
            else:
                self._history_error = False

    def stop(self) -> None:
        self._client.stop()

    @Slot(object)
    def request_output(self, request: OutputRequest) -> None:
        # A direct connection only inserts into the thread-safe queue.
        if not self._client.request_output(request):
            self.output_result.emit(request.request_id, "Another output request is already queued.")
