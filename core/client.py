import socket
from threading import Event

import time
import struct

from core.encryption import StationEncryption
from core.protocol import StationProtocol, Packet
from core.telemetry import TelemetryParser
from models.station_data import StationData
from collections.abc import Callable

class StationClient:
    READ_TAGS = (
        2, 8, 9, 6, 31, 7, 28, 27, 14, 12,
        11, 5, 4, 3, 1, 34, 20, 100, 43, 44, 46
    )

    def __init__(
            self,
            host: str,
            auth_key: str,
            port: int = StationProtocol.PORT
    ):
        self._host = host
        self._port = port
        self._protocol = StationProtocol()
        self._encryption = StationEncryption(auth_key)
        self._socket: socket.socket | None = None
        self._iv: bytes | None = None
        self._authenticated = False
        self._data = StationData()
        self._heartbeat_interval = 20
        self._last_heartbeat: float | None = None
        self._last_received: float | None = None
        self._idle_timeout = 30
        self._probe_timeout = 30
        self._probe_sent_at: float | None = None
        self._stop_event = Event()

    @property
    def data(self) -> StationData:
        return self._data

    @property
    def is_connected(self) -> bool:
        return self._port is not None

    @property
    def is_authenticated(self) -> bool:
        return self._authenticated

    def connect(self) -> None:
        if self._socket is not None:
            return

        self._socket = socket.create_connection(
            (self._host, self._port), timeout=10
        )

        if self._socket is None:
            return

        self._socket.settimeout(8)
        print(f"[+] Connected to {self._host}:{self._port}")

    def disconnect(self) -> None:
        if self._socket is not None:
            self._socket.close()

        self._socket = None
        self._authenticated = False
        self._iv = None
        self._protocol = StationProtocol()
        self._last_heartbeat = None
        self._probe_sent_at = None

    def send_packet(
            self,
            command: int,
            payload: bytes = b"",
            encrypt: bool = False
    ) -> None:
        if self._socket is None:
            raise ConnectionError("Station is not connected.")

        if encrypt and payload:
            if not self._authenticated or self._iv is None:
                raise RuntimeError("Station is not authenticated.")

            payload = self._encryption.encrypt(payload, self._iv)

        packet = self._protocol.build_packet(command, payload)
        self._socket.sendall(packet)

    def receive_packets(self) -> list[Packet]:
        if self._socket is None:
            raise ConnectionError("Station is not connected.")

        data = self._socket.recv(4096)

        if not data:
            self.disconnect()
            raise ConnectionError("Connection closed by station.")

        if self._probe_sent_at is not None:
            print("[<] Station responded.")
            self._probe_sent_at = None

        self._last_received = time.monotonic()
        return self._protocol.parse_stream(data)

    def authenticate(self) -> None:
        if self._socket is None:
            raise ConnectionError("Station is not connected.")

        if self._authenticated:
            return

        self.send_packet(StationProtocol.CMD_P2)

        packet = self.wait_for_packet(StationProtocol.CMD_P3)
        fields = TelemetryParser.decode(packet.payload)
        nonce = fields.get(1)

        if not isinstance(nonce, bytes) or len(nonce) != 16:
            raise ValueError("Invalid station nonce.")

        nonce_str = nonce.decode("ascii")
        token = self._encryption.generate_token(nonce_str)
        token_bytes = token.encode("ascii")

        payload = (
                struct.pack(">H", (2 << 3) | 3)
                + struct.pack(">H", len(token_bytes))
                + token_bytes
        )

        self.send_packet(StationProtocol.CMD_P4, payload)
        packet = self.wait_for_packet(StationProtocol.CMD_P5)

        fields = TelemetryParser.decode(packet.payload)
        print("Authentication response:", fields)

        result = fields.get(3)

        if type(result) is not int or result != 0:
            raise PermissionError(f"Authentication failed: {result}")

        self._iv = nonce
        self._authenticated = True

        print("[+] Authentication successful.")

    def wait_for_packet(self, command: int) -> Packet:
        while True:
            for packet in self.receive_packets():
                if packet.command == command:
                    return packet

    def read_all(self) -> None:
        payload = b"".join(struct.pack(">H", tag)
                           for tag in self.READ_TAGS)
        self.send_packet(StationProtocol.CMD_READ, payload, encrypt=True)

    def decode_payload(self, packet: Packet) -> dict[int, object]:
        if not self._authenticated or self._iv is None:
            raise RuntimeError("Station is not authenticated.")

        if not packet.payload:
            return {}

        return TelemetryParser.decode(
            self._encryption.decrypt(packet.payload, self._iv)
        )

    def process_packet(self, packet: Packet) -> dict[str, object]:
        if packet.command not in (
                StationProtocol.CMD_REPORT, StationProtocol.CMD_READ
        ):
            return {}

        return self._data.update(self.decode_payload(packet))

    def tick(self) -> dict[str, object]:
        if not self._authenticated:
            raise RuntimeError("Station is not authenticated.")

        if (
                self._last_heartbeat is None
                or time.monotonic() - self._last_heartbeat >= self._heartbeat_interval
        ):
            self.heartbeat()

        self.check_connection()
        changes: dict[str, object] = {}

        try:
            packets = self.receive_packets()
        except TimeoutError:
            return {}

        for packet in packets:
            changes.update(self.process_packet(packet))

        return changes

    def check_connection(self) -> None:
        if self._last_received is None:
            return

        time_now = time.monotonic()

        if self._probe_sent_at is not None:
            if time_now - self._probe_sent_at >= self._probe_timeout:
                raise ConnectionError("Station response timeout.")
            return

        if time_now - self._last_received >= self._idle_timeout:
            self.read_all()
            self._probe_sent_at = time.monotonic()
            print("[>] Connection probe sent.")

    def start(self) -> None:
        self._data = StationData()

        self.connect()
        self.authenticate()
        self.subscribe()
        self.read_all()
        self.heartbeat()

    def run(
            self,
            on_data: Callable[[dict[str, object]], None] | None = None,
            on_status: Callable[[str], None] | None = None
    ) -> None:
        try:
            while not self._stop_event.is_set():
                try:
                    if on_status is not None:
                        on_status("connecting")

                    self.start()

                    if on_status is not None:
                        on_status("connected")

                    while not self._stop_event.is_set():
                        changes = self.tick()

                        if changes:
                            if on_data is not None:
                                on_data(changes)
                            else:
                                print("Updated:", changes)

                except PermissionError:
                    raise

                except OSError as e:
                    print(f"[-] Connection lost: {e}")

                finally:
                    self.disconnect()

                if self._stop_event.is_set():
                    return

                if on_status is not None:
                    on_status("reconnecting")

                print("[>] Reconnecting in 5 seconds...")
                self._stop_event.wait(5)
        finally:
            if on_status is not None:
                on_status("disconnected")

    def stop(self) -> None:
        self._stop_event.set()

    def subscribe(self) -> None:
        self.send_packet(StationProtocol.CMD_WRITE,
                         b"\x03\x22\x00\x03",
                         encrypt=True
        )

    def heartbeat(self) -> None:
        self.send_packet(StationProtocol.CMD_HB,
                         b"\x00\x0a\x00\x1e\x00\x12\x00\x01",
                         encrypt=True
        )
        self._last_heartbeat = time.monotonic()