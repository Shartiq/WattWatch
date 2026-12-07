from PySide6.QtCore import QObject, Signal, Slot

from core.client import StationClient

class StationWorker(QObject):
    data_updated = Signal(dict)
    status_changed = Signal(str)
    error = Signal(str)
    finished = Signal()

    def __init__(self, client: StationClient):
        super().__init__()

        self._client = client

    @Slot()
    def run(self) -> None:
        try:
            self._client.run(
                on_data=self.data_updated.emit,
                on_status=self.status_changed.emit
            )
        except Exception as e:
            self.error.emit(str(e))
        finally:
            self.finished.emit()

    def stop(self) -> None:
        self._client.stop()