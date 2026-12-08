from dataclasses import dataclass

from models.live_telemetry import Snapshot


BATTERY_ALERTS = (
    ("low", 25, "Low battery"),
    ("warning", 15, "Battery warning"),
    ("critical", 10, "Critical battery"),
    ("shutdown", 5, "Station may shut down soon"),
)


@dataclass(frozen=True)
class Alert:
    title: str
    body: str
    warning: bool = False


class StableValue:
    def __init__(self):
        self.value = None
        self.candidate = None
        self.since = 0.0

    def update(self, current, now: float, delay: float):
        if current != self.candidate:
            self.candidate, self.since = current, now
        if current != self.value and now - self.since >= delay:
            before, self.value = self.value, current
            return before, current
        return None


class Notifications:
    def __init__(self, settings, deliver):
        self.settings, self.deliver = settings, deliver
        self.connection = StableValue()
        self.charging = StableValue()
        self.temperature = StableValue()
        self.battery = StableValue()
        self._battery_latched: set[str] = set()
        self._last: dict[str, float] = {}
        self._full = False

    def emit(self, key: str, alert: Alert, now: float, quiet: float = 30) -> None:
        if not self.settings.value("notifications/enabled", True, bool):
            return
        if now - self._last.get(key, float("-inf")) >= quiet:
            self._last[key] = now
            self.deliver(alert.title, alert.body, alert.warning)

    def update(self, snapshot: Snapshot, now: float) -> None:
        online = snapshot.status == "connected"
        connection = self.connection.update(online, now, 8)
        if connection and connection[0] is not None and self.settings.value("notifications/connection", True, bool):
            self.emit("connected" if online else "disconnected", Alert(
                "Station connection restored" if online else "Station connection lost",
                "Live telemetry is available." if online else "Waiting for live telemetry.",
                not online,
            ), now)

        activity = snapshot.activity
        if activity is None:
            self.charging = StableValue()
        else:
            charging = activity == "charging"
            changed = self.charging.update(charging, now, 8)
            if changed and changed[0] is not None and self.settings.value("notifications/charging", True, bool):
                self.emit("charging" if charging else "not-charging", Alert(
                    "Charging started" if charging else "Charging stopped",
                    "WattWatch detected a change in charging power.",
                ), now)

        level = snapshot.battery
        if level is not None:
            # Debounce reductions but re-arm levels only after meaningful recovery.
            self.battery.update(level, now, 4)
            stable = self.battery.value
            crossed = []
            for key, default, title in BATTERY_ALERTS:
                threshold = self.settings.value(f"notifications/{key}/threshold", default, int)
                if level >= threshold + 3:
                    self._battery_latched.discard(key)
                if stable is not None and level <= threshold and stable <= threshold and key not in self._battery_latched:
                    self._battery_latched.add(key)
                    if self.settings.value(f"notifications/{key}/enabled", True, bool):
                        crossed.append((threshold, key, title))
            if crossed:
                _, key, title = min(crossed)
                self.emit(key, Alert(title, f"Battery level is {level}%.", True), now)

            if stable == 100 and level == 100 and not self._full:
                self._full = True
                if self.settings.value("notifications/charging", True, bool):
                    self.emit("full", Alert("Battery fully charged", "The station reports 100%."), now)
            elif level <= 97:
                self._full = False
        else:
            self.battery = StableValue()

        reading = snapshot.values.get("temperature")
        threshold = self.settings.value("notifications/temperature_threshold", 50, int)
        if reading is None:
            self.temperature.candidate = None
        else:
            hot = reading >= threshold if self.temperature.value is not True else reading > threshold - 3
            changed = self.temperature.update(hot, now, 8)
            if changed and changed[1] and self.settings.value("notifications/temperature", False, bool):
                self.emit("heat", Alert(
                    "Temperature alert", f"The station reports {reading:g} °C. Your alert is set to {threshold} °C.", True
                ), now)
