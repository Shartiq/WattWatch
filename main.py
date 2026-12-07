import base64
import os
import time

from core.encryption import StationEncryption
from core.protocol import StationProtocol
from core.telemetry import TelemetryParser
from dotenv import load_dotenv
from core.client import StationClient
from core.protocol import StationProtocol
from models.station_data import StationData
from threading import Timer
from PySide6.QtCore import QCoreApplication, QThread, QTimer
from core.station_worker import StationWorker

load_dotenv()

client = StationClient(
    host=os.environ["OUKITEL_HOST"],
    auth_key=os.environ["OUKITEL_AUTHKEY"]
)

app = QCoreApplication([])

thread = QThread()
worker = StationWorker(client)

worker.moveToThread(thread)

thread.started.connect(worker.run)

worker.data_updated.connect(
    lambda data: print("Data:", data)
)

worker.status_changed.connect(
    lambda status: print("Status:", status)
)

worker.error.connect(
    lambda error: print("Error:", error)
)

worker.finished.connect(thread.quit)
thread.finished.connect(app.quit)

thread.start()

QTimer.singleShot(15000, lambda: worker.stop())

app.exec()
thread.wait()
"""
try:
    timer = Timer(15, client.stop)
    timer.start()

    try:
        client.run()
        print("[+] Client stopped successfully.")

    except KeyboardInterrupt:
        print("Stopped by user.")

    finally:
        timer.cancel()

    client.run()

except KeyboardInterrupt:
    print("Stopped by user.")
"""