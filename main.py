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
    client.run()

except KeyboardInterrupt:
    print("Stopped by user.")