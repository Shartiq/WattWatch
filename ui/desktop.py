import time

from PySide6.QtCore import QObject, QRectF, Qt, QTimer, Signal, Slot
from PySide6.QtGui import QAction, QColor, QFont, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from models.live_telemetry import LiveTelemetry, Snapshot, UNKNOWN, duration
from ui.overlay import Overlay


def tray_icon(snapshot: Snapshot) -> QIcon:
    battery = snapshot.battery
    color = "#9AA1AC" if battery is None else (
        "#DF6965" if battery <= 10 else "#C98B59" if battery <= 25 else "#D4B15A"
    )
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor(color), 4))
    painter.setBrush(QColor("#1B1E25"))
    painter.drawRoundedRect(QRectF(3, 12, 51, 40), 6, 6)
    painter.fillRect(QRectF(56, 24, 6, 16), QColor(color))
    painter.setPen(QColor(color))
    painter.setFont(QFont("Segoe UI", 17, QFont.Weight.Bold))
    painter.drawText(QRectF(3, 12, 50, 39), Qt.AlignmentFlag.AlignCenter, str(battery) if battery is not None else "–")
    if snapshot.activity == "charging":
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#82D1BF"))
        painter.drawEllipse(QRectF(46, 4, 13, 13))
    painter.end()
    return QIcon(pixmap)


class DesktopUi(QObject):
    reconnect_requested = Signal()
    exit_requested = Signal()
    snapshot_changed = Signal(object)

    def __init__(self, window, settings):
        super().__init__(window)
        self.window, self.settings = window, settings
        self.telemetry = LiveTelemetry()
        self.overlay = Overlay(settings)
        self.overlay.set_theme(window.theme)
        window.theme_changed.connect(self.overlay.set_theme)
        self.tray_available = QSystemTrayIcon.isSystemTrayAvailable()
        self.tray = QSystemTrayIcon(tray_icon(Snapshot("disconnected")), self)
        self.menu = QMenu(window)
        self.menu.addAction("Open WattWatch", self.open_window)
        self.overlay_action = self.menu.addAction("Show Overlay", self.toggle_overlay)
        self.top_action = self.add_toggle("Always on Top", "overlay/on_top", True)
        self.notification_action = self.add_toggle("Notifications", "notifications/enabled", True)
        self.menu.addSeparator()
        self.menu.addAction("Reconnect", self.reconnect_requested.emit)
        self.menu.addAction("Settings", self.open_settings)
        self.menu.addAction("Exit", self.exit_requested.emit)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self._activated)
        if self.tray_available:
            self.tray.show()
        self.timer = QTimer(self, interval=1000)
        self.timer.timeout.connect(self.refresh)
        self.timer.start()
        self._icon_state = None
        self._snapshot = None
        self.apply_options()
        self.set_overlay_visible(settings.value("system/overlay_on_start", False, bool))
        self.settings.setValue("overlay/visible", self.overlay.isVisible())
        self.window.settings_page.refresh_preference("overlay/visible")
        self.refresh()

    def add_toggle(self, name: str, key: str, default: bool) -> QAction:
        action = self.menu.addAction(name)
        action.setCheckable(True)
        action.setChecked(self.settings.value(key, default, bool))
        action.triggered.connect(lambda checked: self.set_preference(key, checked))
        return action

    def set_preference(self, key, value) -> None:
        self.settings.setValue(key, value)
        self.window.settings_page.refresh_preference(key)
        self.apply_options()

    def apply_options(self) -> None:
        self.top_action.setChecked(self.settings.value("overlay/on_top", True, bool))
        self.notification_action.setChecked(self.settings.value("notifications/enabled", True, bool))
        self.overlay.apply_options(self.tray_available)
        if self._snapshot is not None:
            self.overlay.refresh(self._snapshot)

    def set_overlay_visible(self, visible: bool) -> None:
        self.overlay.setVisible(visible)
        self.overlay_action.setText("Hide Overlay" if visible else "Show Overlay")

    def toggle_overlay(self) -> None:
        self.set_overlay_visible(not self.overlay.isVisible())
        self.settings.setValue("overlay/visible", self.overlay.isVisible())
        self.window.settings_page.refresh_preference("overlay/visible")

    def open_window(self) -> None:
        if self.window.isMinimized():
            self.window.showNormal()
        self.window.show()
        self.window.raise_()
        self.window.activateWindow()

    def open_settings(self) -> None:
        self.open_window()
        self.window.tabs.button(2).click()

    def _activated(self, reason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.open_window()

    @Slot(str)
    def status(self, status: str) -> None:
        self.telemetry.set_status(status)
        self.refresh()

    @Slot(dict, float, float)
    def observe(self, fields, now, _timestamp) -> None:
        self.telemetry.observe(fields, now)
        self.refresh()

    def refresh(self) -> None:
        data = self.telemetry.snapshot(time.monotonic())
        if data != self._snapshot:
            self._snapshot = data
            remaining = data.estimate("remain_time")
            self.overlay.refresh(data)
            self.tray.setToolTip("\n".join((
                f"WattWatch · {data.status.capitalize()}",
                f"Battery: {data.text('battery_pct', '%')}",
                f"Input: {data.text('total_input_power', ' W')}",
                f"Output: {data.text('total_output_power', ' W')}",
                f"Remaining: {duration(remaining) if remaining is not None else UNKNOWN}",
            )))
            icon_state = data.battery, data.activity == "charging"
            if self._icon_state != icon_state:
                self._icon_state = icon_state
                self.tray.setIcon(tray_icon(data))
        self.snapshot_changed.emit(data)

    def notify(self, title: str, message: str, warning: bool = False) -> None:
        if self.tray_available and self.tray.supportsMessages():
            icon = QSystemTrayIcon.MessageIcon.Warning if warning else QSystemTrayIcon.MessageIcon.Information
            self.tray.showMessage(title, message, icon)
        else:
            self.window.show_notice(f"{title} · {message}")

    def close(self) -> None:
        self.timer.stop()
        self.overlay.close()
        self.tray.hide()
