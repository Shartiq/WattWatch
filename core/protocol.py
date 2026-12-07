import struct
from dataclasses import dataclass

@dataclass
class Packet:
    command: int
    packet_id: int
    payload: bytes

class StationProtocol:
    HEADER = b"\xAA\xAA"
    PORT = 6607
    CMD_P2 = 28722
    CMD_P3 = 28723
    CMD_P4 = 28724
    CMD_P5 = 28725
    CMD_ACK = 28726
    CMD_PING = 28727
    CMD_PONG = 28728
    CMD_HB = 28729
    CMD_READ = 17
    CMD_WRITE = 19
    CMD_REPORT = 20

    def __init__(self):
        self._packet_id = 0
        self._buffer = bytearray()

    @staticmethod
    def calculate_checksum(body: bytes) -> int:
        return sum(body) & 0xFF

    @staticmethod
    def stuff(frame: bytes) -> bytes:
        result = bytearray(frame[:2])
        body = frame[2:]

        for i, byte in enumerate(body):
            result.append(byte)

            if (
                    byte == 0xAA
                    and i + 1 < len(body)
                    and body[i + 1] in (0xAA, 0x55)
            ):
                result.append(0x55)
        return bytes(result)

    @staticmethod
    def destuff(frame: bytes) -> bytes:
        result = bytearray(frame[:2])
        body = frame[2:]
        i = 0

        while i < len(body):
            result.append(body[i])

            if (
                    body[i] == 0xAA
                    and i + 1 < len(body)
                    and body[i + 1] == 0x55
            ):
                i += 1
            i += 1
        return bytes(result)

    def build_packet(self, command: int, payload: bytes = b"") -> bytes:
        self._packet_id = (self._packet_id % 65535) + 1

        body = (struct.pack(">H", self._packet_id) +
                struct.pack(">H", command) +
                payload
        )

        return self.stuff(
            self.HEADER +
            struct.pack(">H", len(body) + 1) +
            bytes([self.calculate_checksum(body)]) +
            body
        )

    @staticmethod
    def decode_prefix(data: bytes, count: int, final: bool = False) -> tuple[bytes, int] | None:
        result = bytearray()
        i = 0

        while len(result) < count and i < len(data):
            result.append(data[i])

            if data[i] == 0xAA:
                if i + 1 >= len(data):
                    if not final or len(result) != count:
                        return None
                elif data[i + 1] == 0x55:
                    i += 1
            i += 1

        return None if len(result) != count else (bytes(result), i)


    def parse_stream(self, data: bytes) -> list[Packet]:
        self._buffer.extend(data)
        packets = []

        while True:
            index = self._buffer.find(self.HEADER)

            if index == -1:
                if self._buffer.endswith(b"\xAA"):
                    del self._buffer[:-1]
                else:
                    self._buffer.clear()
                break

            elif index > 0:
                del self._buffer[:index]

            decoded = self.decode_prefix(self._buffer[2:], 2)

            if decoded is None:
                break

            length_bytes, consumed = decoded
            length = struct.unpack(">H", length_bytes)[0]

            if length < 5:
                del self._buffer[0]
                continue

            body_start = 2 + consumed
            decoded_body = self.decode_prefix(
                self._buffer[body_start:], length, final=True
            )

            if decoded_body is None:
                break

            frame_body, body_consumed = decoded_body
            checksum = frame_body[0]
            body = frame_body[1:]

            if checksum != self.calculate_checksum(body):
                del self._buffer[0]
                continue

            packet_id = struct.unpack(">H", body[0:2])[0]
            command = struct.unpack(">H", body[2:4])[0]
            payload = body[4:]

            packets.append(
                Packet(
                    command=command,
                    packet_id=packet_id,
                    payload=payload
                )
            )

            del self._buffer[:body_start + body_consumed]
        return packets