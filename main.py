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

load_dotenv()

client = StationClient(
    host=os.environ["OUKITEL_HOST"],
    auth_key=os.environ["OUKITEL_AUTHKEY"]
)

try:
    client.connect()
    client.authenticate()
    client.subscribe()
    client.read_all()
    client.heartbeat()

    while True:
        changes = client.tick()

        if changes:
            print("Updated:", changes)

except KeyboardInterrupt:
    print("Stopped by user.")

finally:
    client.disconnect()
    print("Disconnected.")