import socket
from threading import Event

import time
import struct

from core.encryption import StationEncryption
from core.output_control import OutputControl, OutputRequest, OutputResult
from core.protocol import StationProtocol, Packet
from core.telemetry import TelemetryParser
from models.station_data import StationData
from collections.abc import Callable


TelemetryReport = Callable[[dict[str, object], float, float], None]


def ignore_output_result(_request_id: int, _error: str) -> None:
    pass


class StationClient:
    REARM_INTERVAL = 12
    READ_TIMEOUT = 90
    SOCKET_POLL_INTERVAL = 2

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
        self._last_rearm: float | None = None
        self._last_received: float | None = None
        self._stop_event = Event()
        self._outputs = OutputControl()

    def request_output(self, request: OutputRequest) -> bool:
        return self._outputs.submit(request)

    @property
    def data(self) -> StationData:
        return self._data

    @property
    def is_connected(self) -> bool:
        return self._socket is not None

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

        self._socket.settimeout(self.SOCKET_POLL_INTERVAL)
        print("[+] Connected to station.")

    def disconnect(self) -> None:
        if self._socket is not None:
            self._socket.close()

        self._socket = None
        self._authenticated = False
        self._iv = None
        self._protocol = StationProtocol()
        self._last_rearm = None
        self._last_received = None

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
        result = fields.get(3)

        if type(result) is not int or result != 0:
            raise PermissionError("Station authentication failed. Check OUKITEL_AUTHKEY.")

        self._iv = nonce
        self._authenticated = True

        print("[+] Authentication successful.")

    def wait_for_packet(self, command: int) -> Packet:
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline and not self._stop_event.is_set():
            try:
                packets = self.receive_packets()
            except TimeoutError:
                continue
            for packet in packets:
                if packet.command == command:
                    return packet
        raise TimeoutError("No station authentication response.")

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

    def process_packet(
        self,
        packet: Packet,
        on_report: TelemetryReport | None = None,
        on_output_result: OutputResult = ignore_output_result,
    ) -> dict[str, object]:
        if packet.command == StationProtocol.CMD_PING:
            self.send_packet(StationProtocol.CMD_PONG)
            return {}

        if packet.command not in (
                StationProtocol.CMD_REPORT, StationProtocol.CMD_READ
        ):
            return {}

        fields = self.decode_payload(packet)
        observed = StationData.observed_fields(fields)
        changes = self._data.apply_observed(observed)
        if observed:
            now = time.monotonic()
            if on_report is not None:
                on_report(observed, now, time.time())
            self._outputs.observe(observed, now, on_output_result)
        return changes

    def _write_output(self, tag: int, enabled: bool) -> None:
        self.send_packet(
            StationProtocol.CMD_WRITE, struct.pack(">H", (tag << 3) | int(enabled)), encrypt=True
        )
        self.read_all()

    def tick(
        self,
        on_report: TelemetryReport | None = None,
        on_output_result: OutputResult = ignore_output_result,
    ) -> dict[str, object]:
        if not self._authenticated:
            raise RuntimeError("Station is not authenticated.")

        if (
                self._last_rearm is None
                or time.monotonic() - self._last_rearm >= self.REARM_INTERVAL
        ):
            self.rearm()

        self.check_connection()
        if not self._stop_event.is_set():
            self._outputs.service(time.monotonic(), self._write_output, on_output_result)
        changes: dict[str, object] = {}

        try:
            packets = self.receive_packets()
        except TimeoutError:
            return {}

        for packet in packets:
            changes.update(self.process_packet(packet, on_report, on_output_result))

        return changes

    def check_connection(self) -> None:
        if self._last_received is None:
            return

        if time.monotonic() - self._last_received >= self.READ_TIMEOUT:
            raise ConnectionError("Station response timeout.")

    def start(self) -> None:
        self._data = StationData()

        self.connect()
        self.authenticate()
        self.rearm()
        self._outputs.start_session(time.monotonic())

    def run(
            self,
            on_data: Callable[[dict[str, object]], None] | None = None,
            on_status: Callable[[str], None] | None = None,
            on_report: TelemetryReport | None = None,
            on_output_result: OutputResult = ignore_output_result,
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
                        changes = self.tick(on_report, on_output_result)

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
                    self._outputs.end_session(on_output_result)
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

    def rearm(self) -> None:
        self.subscribe()
        self.read_all()
        self.heartbeat()
        self._last_rearm = time.monotonic()
