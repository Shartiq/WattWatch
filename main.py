import os
import sqlite3
import sys
from pathlib import Path

from dotenv import load_dotenv
from PySide6.QtCore import QStandardPaths, Qt, QThread
from PySide6.QtWidgets import QApplication

from app_info import APP_NAME, DEVELOPER
from core.client import StationClient
from core.station_worker import StationWorker
from history.store import HistoryRecorder, HistoryStore
from ui.main_window import MainWindow


def main() -> int:
    load_dotenv(Path(__file__).resolve().with_name(".env"))

    host = os.environ.get("OUKITEL_HOST", "").strip()
    auth_key = os.environ.get("OUKITEL_AUTHKEY", "").strip()
    missing = [
        name for name, value in (("OUKITEL_HOST", host), ("OUKITEL_AUTHKEY", auth_key))
        if not value
    ]
    if missing:
        print(f"Set {', '.join(missing)} in .env. See .env.example.", file=sys.stderr)
        return 2

    try:
        client = StationClient(host=host, auth_key=auth_key)
    except ValueError:
        print("OUKITEL_AUTHKEY must be a Base64-encoded 16-byte device key.", file=sys.stderr)
        return 2

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(DEVELOPER)
    data_dir = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation))
    try:
        history = HistoryStore(data_dir / "telemetry.sqlite3")
    except (OSError, sqlite3.Error):
        history = None
    window = MainWindow(history)
    if history is None:
        window.show_notice("Could not open local telemetry history.")
    thread = QThread()
    worker = StationWorker(client, HistoryRecorder(history) if history is not None else None)
    worker.moveToThread(thread)

    thread.started.connect(worker.run)
    worker.finished.connect(thread.quit)
    worker.data_updated.connect(window.update_data)
    worker.status_changed.connect(window.update_status)
    worker.telemetry_observed.connect(window.observe_telemetry)
    worker.output_result.connect(window.overview.finish_request)
    window.overview.output_requested.connect(worker.request_output, Qt.ConnectionType.DirectConnection)
    worker.error.connect(window.show_notice)
    app.aboutToQuit.connect(worker.stop)

    window.show()
    thread.start()
    exit_code = app.exec()
    worker.stop()
    thread.quit()
    thread.wait()
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
