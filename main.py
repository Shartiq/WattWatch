#import base64
import os

#from core.encryption import StationEncryption
#from core.protocol import StationProtocol
from core.telemetry import TelemetryParser
from dotenv import load_dotenv
from core.client import StationClient
from core.protocol import StationProtocol

load_dotenv()

client = StationClient(
    host=os.environ["OUKITEL_HOST"],
    auth_key=os.environ["OUKITEL_AUTHKEY"]
)

try:
    client.connect()
    client.authenticate()

    client.subscribe()
    print("[>] Subscribed.")

    client.read_all()
    print("[>] Telemetry requested.")

    client.heartbeat()
    print("[>] Heartbeat sent.")

    while True:
        for packet in client.receive_packets():
            print(f"[<] Command: {packet.command}")

            if packet.command not in (
                StationProtocol.CMD_READ,
                StationProtocol.CMD_REPORT
            ):
                continue

            fields = client.decode_payload(packet)

            print("Telemetry:", fields)

            if 1 in fields:
                print("Battery:", fields[1], "%")

            if 5 in fields:
                print("Output:", fields[5], "W")

            if 4 in fields:
                print("Input:", fields[4], "W")

            if 2 in fields:
                print("Remaining:", fields[2], "min")

except TimeoutError:
    print("No more data received (timeout).")

except KeyboardInterrupt:
    print("Stopped by user.")

finally:
    client.disconnect()
    print("Disconnected.")