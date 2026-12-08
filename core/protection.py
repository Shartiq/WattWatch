from models.live_telemetry import Snapshot


class PowerProtection:
    """Only schedule an action during a continuous, fresh battery-discharge episode."""

    def __init__(self, settings, render, execute, notify):
        self.settings, self.render, self.execute, self.notify = settings, render, execute, notify
        self.pending: tuple[str, float] | None = None
        self.latched = False
        self.low_since: float | None = None
        self.last_tick: float | None = None

    def cancel(self) -> None:
        self.pending = None
        self.low_since = None
        self.latched = True
        self.render(None, 0)

    def update(self, snapshot: Snapshot, now: float) -> None:
        interrupted = self.last_tick is not None and now - self.last_tick > 4
        self.last_tick = now
        if interrupted and self.pending:
            self.cancel()
            return
        battery = snapshot.battery
        action = self.settings.value("protection/action", "notify", str)
        threshold = self.settings.value("protection/threshold", 5, int)
        enabled = self.settings.value("protection/enabled", False, bool)
        if not enabled or (battery is not None and battery > threshold + 2) or snapshot.activity == "charging":
            self.cancel()
            self.latched = False
            return
        input_power = snapshot.values.get("total_input_power")
        output_power = snapshot.values.get("total_output_power")
        safe = (
            snapshot.status == "connected" and battery is not None and battery <= threshold
            and input_power == 0 and output_power is not None and output_power > 5
            and snapshot.activity == "discharging"
        )
        if not safe or (self.pending is not None and self.pending[0] != action):
            self.low_since = None
            if self.pending:
                self.cancel()
            return
        if self.pending is not None:
            _, deadline = self.pending
            remaining = deadline - now
            if remaining > 0:
                self.render(action, remaining)
            else:
                self.cancel()
                self.execute(action)
            return
        if self.latched:
            return
        if self.low_since is None:
            self.low_since = now
        if now - self.low_since < 8:
            return
        self.latched = True
        if action == "notify":
            self.notify("Power protection", f"The station is discharging at {battery}%. Save your work.", True)
        elif action in ("hibernate", "shutdown"):
            wait = max(30, self.settings.value("protection/countdown", 60, int))
            self.pending = action, now + wait
            self.render(action, wait)
