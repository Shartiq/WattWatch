import os
import sys

from dotenv import load_dotenv
from PySide6.QtCore import QThread
from PySide6.QtWidgets import QApplication

from core.client import StationClient
from core.station_worker import StationWorker
from ui.main_window import MainWindow


load_dotenv()

app = QApplication(sys.argv)

client = StationClient(
    host=os.environ["OUKITEL_HOST"],
    auth_key=os.environ["OUKITEL_AUTHKEY"]
)

window = MainWindow()

thread = QThread()
worker = StationWorker(client)

worker.moveToThread(thread)

thread.started.connect(worker.run)
worker.finished.connect(thread.quit)

worker.data_updated.connect(window.update_data)
worker.status_changed.connect(window.update_status)
worker.error.connect(lambda error: print("Error:", error))

app.aboutToQuit.connect(worker.stop)

window.show()
thread.start()

exit_code = app.exec()

worker.stop()
thread.quit()
thread.wait()

sys.exit(exit_code)