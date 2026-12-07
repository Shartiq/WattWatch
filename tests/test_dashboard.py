import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSize
from PySide6.QtWidgets import QApplication

from ui.main_window import MainWindow, format_duration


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
        self.assertIs(window.stack.currentWidget(), window.loading_page)
        self.assertFalse(window.windowIcon().pixmap(QSize(24, 24)).isNull())

        window.update_status("connected")
        window.update_data({
            "battery_pct": 100,
            "total_input_power": 0,
            "remain_time": 5940,
            "remain_charging_time": 135,
            "usb_switch": True,
        })
        self.assertIs(window.stack.currentWidget(), window.dashboard_page)
        self.assertEqual(window.battery_detail.text(), "Fully charged")
        self.assertEqual(window.input_label.text(), "0 W")
        self.assertEqual(window.remaining_label.text(), "99 h+")
        self.assertTrue(window.remaining_label.toolTip())
        self.assertEqual(window.charging_time_label.text(), "2 h 15 min")
        self.assertEqual(window.usb_label.text(), "ON")

        window.update_status("reconnecting")
        self.assertIs(window.stack.currentWidget(), window.loading_page)
        self.assertEqual(window.remaining_label.text(), "—")
        self.assertFalse(window.remaining_label.toolTip())
        self.assertEqual(window.usb_label.text(), "—")
