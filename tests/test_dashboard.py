import os
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest
from threading import Event
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings, QSize, QTimer
from PySide6.QtWidgets import QApplication
from PySide6.QtWidgets import QCheckBox, QDialogButtonBox, QLineEdit, QPushButton

from history.store import HistoryStore, Sample
from models.live_telemetry import Snapshot
from core.device_setup import Device
from core.monitor import Monitor
from ui.confirm_power import confirm_ac_off
from ui.main_window import MainWindow
from ui.overview import format_duration
from ui.setup_wizard import SetupWizard
from ui.styles import DARK, LIGHT


class DashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_time_units_and_station_limit(self):
        for minutes, expected in (
            (0, "0 min"),
            (59, "59 min"),
            (60, "1 h"),
            (135, "2 h 15 min"),
            (5939, "98 h 59 min"),
            (5940, "99 h+"),
            (5941, "99 h 1 min"),
        ):
            with self.subTest(minutes=minutes):
                self.assertEqual(format_duration(minutes), expected)

    def test_reconnection_clears_dashboard_values(self):
        window = MainWindow()
        self.addCleanup(window.close)
        overview = window.overview
        self.assertIs(window.overview_stack.currentWidget(), window.loading_page)
        self.assertFalse(window.windowIcon().pixmap(QSize(24, 24)).isNull())

        window.update_status("connected")
        window.update_data({
            "battery_pct": 100,
            "total_input_power": 0,
            "remain_time": 5940,
            "remain_charging_time": 135,
            "usb_switch": True,
        })
        self.assertIs(window.overview_stack.currentWidget(), window.overview_view)
        overview.refresh_live(Snapshot("connected", {
            "battery_pct": 100, "remain_time": 5940, "remain_charging_time": 135,
            "total_input_power": 0, "total_output_power": 100,
        }))
        self.assertEqual(overview.battery_detail.text(), "Fully charged")
        self.assertEqual(overview.input_label.text(), "0 W")
        self.assertEqual(overview.remaining_label.text(), "99 h+")
        self.assertTrue(overview.remaining_label.toolTip())
        self.assertEqual(overview.charging_time_label.text(), "—")
        self.assertEqual(overview.usb_label.text(), "ON")

        window.tabs.button(1).click()
        window.update_status("reconnecting")
        self.assertIs(window.pages.currentWidget(), window.analytics_page)
        self.assertIs(window.overview_stack.currentWidget(), window.loading_page)
        self.assertEqual(overview.remaining_label.text(), "—")
        self.assertFalse(overview.remaining_label.toolTip())
        self.assertEqual(overview.usb_label.text(), "—")

    def test_output_blocks_repeated_clicks_and_waits_for_telemetry(self):
        window = MainWindow()
        self.addCleanup(window.close)
        overview = window.overview
        requests = []
        overview.output_requested.connect(requests.append)
        window.update_status("connected")
        window.update_data({"battery_pct": 70})
        window.observe_telemetry({"usb_switch": False}, time.monotonic(), time.time())
        overview.request_toggle("usb_switch")
        overview.request_toggle("usb_switch")
        self.assertEqual(len(requests), 1)
        self.assertEqual(overview.usb_label.text(), "OFF")
        self.assertIn("Awaiting USB", overview.output_activity.text())
        window.observe_telemetry({"usb_switch": True}, time.monotonic(), time.time())
        overview.finish_request(requests[0].request_id, "")
        self.assertEqual(overview.usb_label.text(), "ON")

    def test_ac_off_cancel_and_connection_change_send_nothing(self):
        window = MainWindow()
        self.addCleanup(window.close)
        requests = []
        overview = window.overview
        overview.output_requested.connect(requests.append)
        window.update_status("connected")
        window.observe_telemetry({"ac_switch": True}, time.monotonic(), time.time())
        with patch("ui.overview.confirm_ac_off", return_value=False):
            overview.request_toggle("ac_switch")
        self.assertEqual(requests, [])

        def reconnect(_parent):
            window.update_status("reconnecting")
            window.update_status("connected")
            window.observe_telemetry({"ac_switch": True}, time.monotonic(), time.time())
            return True

        with patch("ui.overview.confirm_ac_off", side_effect=reconnect):
            overview.request_toggle("ac_switch")
        self.assertEqual(requests, [])

    def test_ac_dialog_requires_both_acknowledgement_and_phrase(self):
        parent = MainWindow()
        self.addCleanup(parent.close)
        enabled = []

        def fill_modal() -> None:
            dialog = QApplication.activeModalWidget()
            if dialog is None:
                return
            try:
                field = dialog.findChild(QLineEdit)
                check = dialog.findChild(QCheckBox)
                button = dialog.findChild(QPushButton, "dangerButton")
                field.setText("AC OFF")
                enabled.append(button.isEnabled())
                check.setChecked(True)
                enabled.append(button.isEnabled())
                field.setText("OFF")
                enabled.append(button.isEnabled())
            finally:
                dialog.findChild(QDialogButtonBox).button(
                    QDialogButtonBox.StandardButton.Cancel
                ).click()

        QTimer.singleShot(0, fill_modal)
        self.assertFalse(confirm_ac_off(parent))
        self.assertEqual(enabled, [False, True, False])

    def test_theme_persists_and_changes_chart_palette(self):
        with TemporaryDirectory() as directory:
            path = str(Path(directory) / "appearance.ini")
            settings = QSettings(path, QSettings.Format.IniFormat)
            first = MainWindow(settings=settings)
            first.settings_page.theme.setCurrentIndex(1)
            settings.sync()
            first.close()

            second = MainWindow(settings=QSettings(path, QSettings.Format.IniFormat))
            self.addCleanup(second.close)
            self.assertEqual(second.settings_page.appearance, "light")
            self.assertEqual(second.analytics_page.charts[0].theme, LIGHT)

    def test_analytics_shows_measured_statistics_from_sqlite(self):
        with TemporaryDirectory() as directory:
            store = HistoryStore(Path(directory) / "history.sqlite3")
            now = time.time()
            store.add(Sample(now - 60, "one", 55, 0, 120, 27))
            store.add(Sample(now - 30, "one", 54, 0, 120, 29))
            window = MainWindow(history=store)
            self.addCleanup(window.close)
            window.tabs.button(1).click()
            self.assertEqual(window.analytics_page.summary["output_average"].text(), "120.0 W")
            self.assertIn("1.0 Wh", window.analytics_page.summary["output_wh"].text())
            self.assertEqual(window.analytics_page.summary["battery_change"].text(), "-1 pp")
            self.assertEqual(window.analytics_page.range_choice.count(), 4)

    def process_until(self, predicate, timeout=3):
        deadline = time.monotonic() + timeout
        while not predicate() and time.monotonic() < deadline:
            self.app.processEvents()
            time.sleep(0.01)
        self.assertTrue(predicate(), "Timed out waiting for a Qt worker")

    def test_monitor_stops_old_worker_before_starting_replacement(self):
        events = []

        class FakeClient:
            def __init__(self, host, _key):
                self.host = host
                self.stopped = Event()

            def run(self, on_status, **_kwargs):
                events.append(("start", self.host))
                on_status("connected")
                self.stopped.wait(2)
                events.append(("stop", self.host))
                on_status("disconnected")

            def stop(self):
                self.stopped.set()

        with TemporaryDirectory() as root:
            settings = QSettings(str(Path(root) / "test.ini"), QSettings.Format.IniFormat)
            monitor = Monitor(None, settings)
            try:
                with patch("core.monitor.StationClient", FakeClient):
                    monitor.configure("first", "")
                    self.process_until(lambda: len(events) >= 1)
                    monitor.configure("second", "")
                    self.process_until(lambda: len(events) >= 3)
                    self.assertEqual(events[:3], [("start", "first"), ("stop", "first"), ("start", "second")])
                    monitor.pause()
                    self.process_until(lambda: monitor.thread is None)
                    self.assertEqual(events[-1], ("stop", "second"))
            finally:
                monitor.shutdown()

    def test_wizard_test_and_save_use_mocked_station_and_vault(self):
        from base64 import b64encode
        from unittest.mock import Mock

        vault = Mock()
        device = Device("192.0.2.1", b64encode(bytes(16)).decode())
        wizard = SetupWizard(vault, DARK, device)
        wizard.show()
        try:
            wizard.next()
            wizard.next()
            wizard.next()
            self.assertEqual(wizard.currentId(), wizard.connection_id)
            with patch("ui.setup_wizard.test_connection", return_value="") as connection:
                wizard.test()
                self.process_until(lambda: wizard.job is None)
                connection.assert_called_once_with(device)
            wizard.next()
            wizard.accept()
            vault.save.assert_called_once_with(device)
            self.assertEqual(wizard.device, device)
        finally:
            wizard.close()
