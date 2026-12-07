import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from PySide6.QtCore import QThread
from PySide6.QtWidgets import QApplication

from core.client import StationClient
from core.station_worker import StationWorker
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
    window = MainWindow()
    thread = QThread()
    worker = StationWorker(client)
    worker.moveToThread(thread)

    thread.started.connect(worker.run)
    worker.finished.connect(thread.quit)
    worker.data_updated.connect(window.update_data)
    worker.status_changed.connect(window.update_status)
    worker.error.connect(lambda error: print("Error:", error, file=sys.stderr))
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
