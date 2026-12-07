import struct

class TelemetryParser:
    TYPE_FALSE = 0
    TYPE_TRUE = 1
    TYPE_NUMBER = 2
    TYPE_BINARY = 3
    TYPE_STRUCT = 4
    TYPE_BINARY_ALT = 5

    @staticmethod
    def decode_header(header: int) -> tuple[int, int]:
        return header >> 3, header & 0x07

    @staticmethod
    def decode_number(data: bytes, offset: int) -> tuple[int | float, int]:
        if not 0 <= offset < len(data):
            raise ValueError(f"Invalid offset: {offset}")

        control = data[offset]
        offset += 1
        sign = (control >> 7) & 0x01
        decimal_places = (control >> 3) & 0x0F
        length = (control & 0x07) + 1

        if offset + length > len(data):
            raise ValueError("Not enough bytes to decode number.")

        value = int.from_bytes(data[offset:offset + length], "big")
        offset += length

        if sign == 1:
            value = -value
        if decimal_places > 0:
            value /= 10 ** decimal_places

        return value, offset

    @staticmethod
    def decode_binary(data: bytes, offset: int) -> tuple[bytes, int]:
        if offset < 0 or offset + 2 > len(data):
            raise ValueError("Not enough bytes to decode binary length.")

        length = struct.unpack(">H", data[offset:offset + 2])[0]
        offset += 2

        if offset + length > len(data):
            raise ValueError("Not enough bytes to decode binary value.")

        value = data[offset:offset + length]
        offset += length

        return value, offset

    @classmethod
    def decode_struct(cls, data: bytes, offset: int) -> tuple[dict, int]:
        if offset < 0 or offset + 2 > len(data):
            raise ValueError("Not enough bytes to decode struct count.")

        count = struct.unpack(">H", data[offset:offset + 2])[0]
        offset += 2

        result = {}

        for _ in range(count):
            tag, value, offset = cls.decode_field(data, offset)
            result[tag] = value

        return result, offset

    @classmethod
    def decode_field(cls, data: bytes, offset: int) -> tuple[int, object, int]:
        if offset + 2 > len(data):
            raise ValueError("Not enough bytes to decode field header.")

        header = struct.unpack(">H", data[offset:offset + 2])[0]
        offset += 2

        tag, data_type = cls.decode_header(header)

        if data_type == cls.TYPE_FALSE:
            value = False
        elif data_type == cls.TYPE_TRUE:
            value = True
        elif data_type == cls.TYPE_NUMBER:
            value, offset = cls.decode_number(data, offset)
        elif data_type in (cls.TYPE_BINARY, cls.TYPE_BINARY_ALT):
            value, offset = cls.decode_binary(data, offset)
        elif data_type == cls.TYPE_STRUCT:
            value, offset = cls.decode_struct(data, offset)
        else:
            raise ValueError(f"Unknown data type: {data_type}")

        return tag, value, offset

    @classmethod
    def decode(cls, data: bytes) -> dict[int, object]:
        result = {}
        offset = 0
        while offset < len(data):
            tag, value, offset = cls.decode_field(data, offset)
            result[tag] = value
        return result