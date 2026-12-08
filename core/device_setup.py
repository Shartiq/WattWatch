import ctypes
import ipaddress
import socket
import sys
import time
from ctypes import wintypes
from dataclasses import dataclass, field

from core.client import StationClient
from core.encryption import StationEncryption
from core.protocol import StationProtocol


MODEL = "OUKITEL P2001E Plus"


@dataclass(frozen=True)
class Device:
    host: str
    key: str = field(repr=False)

    def validate(self) -> None:
        if not self.host or len(self.host) > 253 or any(c.isspace() for c in self.host):
            raise ValueError("Enter the station's LAN IP address or hostname.")
        try:
            StationEncryption(self.key)
        except ValueError:
            raise ValueError("Enter a Base64-encoded 16-byte device key.") from None


class _Credential(ctypes.Structure):
    _fields_ = [
        ("flags", wintypes.DWORD), ("kind", wintypes.DWORD), ("target", wintypes.LPWSTR),
        ("comment", wintypes.LPWSTR), ("last_written", wintypes.FILETIME),
        ("length", wintypes.DWORD), ("blob", ctypes.POINTER(ctypes.c_ubyte)),
        ("persist", wintypes.DWORD), ("attribute_count", wintypes.DWORD),
        ("attributes", wintypes.LPVOID), ("alias", wintypes.LPWSTR), ("username", wintypes.LPWSTR),
    ]


class CredentialVault:
    target = "Shartiq.WattWatch.Station"

    def _api(self):
        if sys.platform != "win32":
            raise OSError("Windows Credential Manager is unavailable.")
        return ctypes.WinDLL("Advapi32", use_last_error=True)

    def load(self) -> Device | None:
        api = self._api()
        record = ctypes.POINTER(_Credential)()
        api.CredReadW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(type(record))]
        api.CredReadW.restype = wintypes.BOOL
        api.CredFree.argtypes = [wintypes.LPVOID]
        api.CredFree.restype = None
        if not api.CredReadW(self.target, 1, 0, ctypes.byref(record)):
            error = ctypes.get_last_error()
            if error == 1168:
                return None
            raise ctypes.WinError(error)
        try:
            data = record.contents
            device = Device(data.username or "", ctypes.string_at(data.blob, data.length).decode("ascii"))
            device.validate()
            return device
        finally:
            api.CredFree(record)

    def save(self, device: Device) -> None:
        device.validate()
        api = self._api()
        api.CredWriteW.argtypes = [ctypes.POINTER(_Credential), wintypes.DWORD]
        api.CredWriteW.restype = wintypes.BOOL
        blob = (ctypes.c_ubyte * len(device.key)).from_buffer_copy(device.key.encode("ascii"))
        try:
            data = _Credential(kind=1, target=self.target, length=len(blob), blob=blob,
                               persist=2, username=device.host)
            if not api.CredWriteW(ctypes.byref(data), 0):
                raise ctypes.WinError(ctypes.get_last_error())
        finally:
            ctypes.memset(ctypes.addressof(blob), 0, len(blob))


def discover() -> list[str]:
    """One local broadcast using the reference LAN discovery protocol."""
    found = set()
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.bind(("", 0))
        sock.sendto(StationProtocol().build_packet(28720), ("255.255.255.255", 6606))
        deadline = time.monotonic() + 2.5
        while (remaining := deadline - time.monotonic()) > 0 and len(found) < 16:
            sock.settimeout(remaining)
            try:
                payload, address = sock.recvfrom(2048)
            except TimeoutError:
                break
            if ipaddress.ip_address(address[0]).is_private and any(
                frame.command == 28721 for frame in StationProtocol().parse_stream(payload)
            ):
                found.add(address[0])
    return sorted(found)


def test_connection(device: Device) -> str:
    device.validate()
    client = StationClient(device.host, device.key)
    try:
        try:
            client.connect()
            client.authenticate()
        except PermissionError:
            return "Authentication failed. Check the device key."
        except (TimeoutError, OSError):
            return "The station did not answer. Check its address, Wi-Fi and TCP port 6607."
        except ValueError:
            return "The station returned an unexpected authentication response."
        client.rearm()  # Reporting subscription only; no AC, USB or DC changes.
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            try:
                for packet in client.receive_packets():
                    if "battery_pct" in client.process_packet(packet):
                        return ""
            except TimeoutError:
                continue
        return "Authenticated, but no battery reading arrived. Check that the station is awake."
    finally:
        client.disconnect()
