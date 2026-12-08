import csv
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from PySide6.QtCore import QPoint, QRect, QSize

from core.notifications import Notifications
from core.protection import PowerProtection
from history.store import HistoryStore, Sample
from models.live_telemetry import LiveTelemetry, Snapshot
from ui.overlay import visible_position


class Settings:
    def __init__(self, values=None):
        self.values = values or {}

    def value(self, key, default, _type=None):
        return self.values.get(key, default)


def discharging(battery=5):
    return Snapshot("connected", {
        "battery_pct": battery, "total_input_power": 0, "total_output_power": 100,
        "remain_time": 5940, "remain_charging_time": 5940,
    })


class DesktopFeatureTests(unittest.TestCase):
    def test_discharge_hides_duplicate_charging_estimate(self):
        snapshot = discharging()
        self.assertEqual(snapshot.estimate("remain_time"), 5940)
        self.assertIsNone(snapshot.estimate("remain_charging_time"))
        charging = Snapshot("connected", {
            **snapshot.values, "dc_input": 80, "total_input_power": 100,
            "remain_charging_time": 70,
        })
        self.assertEqual(charging.estimate("remain_charging_time"), 70)
        self.assertIsNone(charging.estimate("remain_time"))
        self.assertIsNone(Snapshot("connected", {"remain_time": 65535}).estimate("remain_time"))

    def test_telemetry_expires_and_cannot_revive_during_reconnect(self):
        live = LiveTelemetry()
        live.set_status("connected")
        live.observe({"battery_pct": 50}, 10)
        self.assertEqual(live.snapshot(39).battery, 50)
        self.assertIsNone(live.snapshot(40).battery)
        live.set_status("reconnecting")
        live.observe({"battery_pct": 90}, 42)
        live.set_status("connected")
        self.assertIsNone(live.snapshot(43).battery)

    def test_overlay_clamps_to_a_monitor_after_unplug(self):
        left = QRect(-1920, 0, 1920, 1080)
        right = QRect(0, 0, 1920, 1080)
        self.assertEqual(visible_position(QPoint(-10, 1050), QSize(200, 100), [left, right]), QPoint(-200, 980))
        self.assertEqual(visible_position(QPoint(-500, 20), QSize(200, 100), [right]), QPoint(0, 20))

    def test_notification_requires_a_stable_threshold_and_does_not_spam(self):
        deliver = Mock()
        engine = Notifications(Settings(), deliver)
        engine.update(discharging(9), 0)
        deliver.assert_not_called()
        for time in (4, 5, 15, 35):
            engine.update(discharging(9), time)
        deliver.assert_called_once_with("Critical battery", "Battery level is 9%.", True)

    def test_protection_aborts_on_stale_data_charging_or_user_cancel(self):
        for reason in ("stale", "charge", "cancel"):
            with self.subTest(reason=reason):
                render, execute = Mock(), Mock()
                prefs = Settings({"protection/enabled": True, "protection/action": "shutdown"})
                gate = PowerProtection(prefs, render, execute, Mock())
                gate.update(discharging(), 0)
                gate.update(discharging(), 8)
                self.assertIsNotNone(gate.pending)
                if reason == "cancel":
                    gate.cancel()
                else:
                    snapshot = Snapshot("waiting for telemetry") if reason == "stale" else Snapshot(
                        "connected", {"battery_pct": 5, "ac_input": 50}
                    )
                    gate.update(snapshot, 9)
                gate.update(discharging(), 70)
                self.assertIsNone(gate.pending)
                execute.assert_not_called()

    def test_default_protection_is_off_and_execution_is_mocked(self):
        execute = Mock()
        settings = Settings({"protection/action": "hibernate"})
        gate = PowerProtection(settings, Mock(), execute, Mock())
        gate.update(discharging(), 1)
        gate.update(discharging(), 99)
        execute.assert_not_called()
        settings.values["protection/enabled"] = True
        gate.update(discharging(), 100)
        gate.update(discharging(), 108)
        for timestamp in range(109, 170):
            gate.update(discharging(), timestamp)
        execute.assert_called_once_with("hibernate")

    def test_retention_and_csv_preserve_unknown_values(self):
        with TemporaryDirectory() as root:
            store = HistoryStore(Path(root) / "history.sqlite3")
            store.add(Sample(100, "s1", output_w=0))
            store.add(Sample(130, "s1", output_w=120))
            destination = Path(root) / "readings.csv"
            store.export_csv(destination, 0, 200)
            with destination.open(encoding="utf-8-sig") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(rows[0]["battery_pct"], "")
            self.assertEqual(rows[0]["output_w"], "0.0")
            store.prune_before(130)
            self.assertEqual(len(store.between(0, 200)), 1)
