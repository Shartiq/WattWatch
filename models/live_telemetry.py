from dataclasses import dataclass, field

from models.station_data import StationData


LIVE_SECONDS = 30
UNKNOWN = "—"


def duration(minutes: int, *, station_limit: bool = True) -> str:
    if station_limit and minutes == 5940:
        return "99 h+"
    hours, remainder = divmod(minutes, 60)
    if not hours:
        return f"{remainder} min"
    return f"{hours} h" + (f" {remainder} min" if remainder else "")


@dataclass(frozen=True)
class Snapshot:
    status: str
    values: dict[str, object] = field(default_factory=dict)

    @property
    def battery(self) -> int | None:
        value = self.values.get("battery_pct")
        return value if type(value) is int else None

    @property
    def activity(self) -> str | None:
        charging_shares = [self.values.get(field) for field in ("ac_input", "dc_input")]
        if any(value is not None and value > 0 for value in charging_shares):
            return "charging"
        incoming = self.values.get("total_input_power")
        outgoing = self.values.get("total_output_power")
        if incoming is None or outgoing is None:
            return None
        if incoming - outgoing > 5 and None in charging_shares and self.battery != 100:
            return "charging"
        if outgoing - incoming > 5:
            return "discharging"
        return "idle"

    def estimate(self, field: str) -> int | None:
        value = self.values.get(field)
        if type(value) is not int or not 0 < value < 65535:
            return None
        if field == "remain_charging_time" and (self.activity != "charging" or self.battery == 100):
            return None
        if field == "remain_time" and self.activity == "charging":
            return None
        return value

    def text(self, field: str, unit: str = "") -> str:
        value = self.values.get(field)
        return UNKNOWN if value is None else f"{value:g}{unit}"


class LiveTelemetry:
    def __init__(self):
        self.status = "disconnected"
        self._fields: dict[str, tuple[object, float]] = {}

    def set_status(self, status: str) -> None:
        self.status = status
        if status != "connected":
            self._fields.clear()

    def observe(self, fields: dict[str, object], now: float) -> None:
        if self.status == "connected":
            self._fields.update({
                key: (value, now) for key, value in fields.items()
                if key in StationData.TAG_MAP.values() and StationData.validate_field(key, value)
            })

    def snapshot(self, now: float) -> Snapshot:
        values = {
            key: value for key, (value, timestamp) in self._fields.items()
            if 0 <= now - timestamp < LIVE_SECONDS
        }
        status = "waiting for telemetry" if self.status == "connected" and not values else self.status
        return Snapshot(status, values)
