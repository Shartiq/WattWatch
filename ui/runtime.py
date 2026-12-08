import sqlite3
import sys
import time
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Slot
from PySide6.QtWidgets import QFileDialog, QMessageBox

from core.device_setup import CredentialVault, Device, MODEL
from core.monitor import Monitor
from core.notifications import Alert, Notifications
from core.protection import PowerProtection
from core.windows_integration import power_action, set_autostart
from ui.desktop import DesktopUi
from ui.main_window import MainWindow
from ui.protection_dialog import ProtectionDialog
from ui.setup_wizard import SetupWizard


class Runtime(QObject):
    def __init__(self, app, settings, history, *, dry_run=False, vault=None):
        super().__init__()
        self.app, self.settings, self.history = app, settings, history
        self.vault = CredentialVault() if vault is None else vault
        self.device: Device | None = None
        self.dry_run = dry_run
        self.setup_busy = False
        self.test_requested = False
        self.test_timeout = QTimer(self, interval=25000, singleShot=True)
        self.test_timeout.timeout.connect(self.connection_test_timeout)
        self._protection_edit = False
        self.window = MainWindow(history, settings)
        self.desktop = DesktopUi(self.window, settings)
        self.monitor = Monitor(history, settings)
        self.alerts = Notifications(settings, self.desktop.notify)
        self.countdown = ProtectionDialog(self.window)
        self.protection = PowerProtection(settings, self.countdown.show_countdown, self.execute_power, self.desktop.notify)
        self.countdown.cancelled.connect(self.protection.cancel)
        self._accepted_power = {
            "protection/enabled": settings.value("protection/enabled", False, bool),
            "protection/action": settings.value("protection/action", "notify", str),
        }
        self.monitor.data.connect(self.window.update_data)
        self.monitor.status.connect(self.window.update_status)
        self.monitor.status.connect(self.desktop.status)
        self.monitor.observed.connect(self.window.observe_telemetry)
        self.monitor.observed.connect(self.desktop.observe)
        self.monitor.result.connect(self.window.overview.finish_request)
        self.window.overview.output_requested.connect(self.monitor.request_output)
        self.window.overview.output_error.connect(self.output_error)
        self.monitor.error.connect(self.window.show_notice)
        self.desktop.snapshot_changed.connect(self.live)
        self.desktop.reconnect_requested.connect(self.reconnect)
        self.desktop.exit_requested.connect(app.quit)
        self.window.window_closed.connect(app.quit)
        self.window.close_to_tray = lambda: self.desktop.tray_available and settings.value(
            "system/close_to_tray", False, bool
        )
        self.window.settings_page.action_requested.connect(self.action)
        self.window.settings_page.preference_changed.connect(self.preference)
        self.window.analytics_page.export_requested.connect(self.action)
        if not self.desktop.tray_available:
            self.window.settings_page._options["overlay/click_through"][0].setEnabled(False)
        if sys.platform != "win32":
            self.window.settings_page._options["system/autostart"][0].setEnabled(False)
        app.aboutToQuit.connect(self.stop)

    def start(self, device: Device | None) -> None:
        if device is None:
            self.setup()
            return
        self.connect_device(device)
        if self.settings.value("system/minimized", False, bool):
            if not self.desktop.tray_available:
                self.window.showMinimized()
        else:
            self.window.show()

    def connect_device(self, device: Device) -> None:
        if self.device and self.device != device:
            self.settings.setValue("protection/enabled", False)
            self.window.settings_page.refresh_preference("protection/enabled")
            self._accepted_power["protection/enabled"] = False
        self.device = device
        self.window.settings_page.device_info.setText(f"{MODEL} · {device.host}")
        self.monitor.configure(device.host, device.key)

    def setup(self) -> None:
        if self.setup_busy:
            return
        self.setup_busy = True
        self.monitor.stopped.connect(self.open_setup)
        self.protection.cancel()
        self.monitor.pause()

    @Slot()
    def open_setup(self) -> None:
        self.monitor.stopped.disconnect(self.open_setup)
        wizard = SetupWizard(self.vault, self.window.theme, self.device, self.window)
        wizard.exec()
        self.setup_busy = False
        if wizard.device:
            self.connect_device(wizard.device)
            self.desktop.open_window()
        elif self.device:
            self.monitor.reconnect()
        else:
            self.app.quit()
        wizard.deleteLater()

    @Slot()
    def reconnect(self) -> None:
        if not self.setup_busy and self.device:
            self.test_requested = True
            self.test_timeout.start()
            self.desktop.status("reconnecting")
            self.monitor.reconnect()

    @Slot(object)
    def live(self, snapshot) -> None:
        now = time.monotonic()
        self.window.overview.refresh_live(snapshot)
        self.window.settings_page.device_status.setText(snapshot.status.capitalize())
        self.alerts.update(snapshot, now)
        configured_host = self.device.host if self.device else ""
        notify_only = self.settings.value("protection/action", "notify", str) == "notify"
        host_approved = bool(configured_host) and self.settings.value("protection/host", "", str) == configured_host
        if not self._protection_edit and (notify_only or host_approved):
            self.protection.update(snapshot, now)
        if self.test_requested and snapshot.battery is not None:
            self.test_requested = False
            self.test_timeout.stop()
            self.desktop.notify("Connection test", "Authenticated and received a current battery reading.")

    def connection_test_timeout(self):
        self.test_requested = False
        self.desktop.notify("Connection test", "No current battery reading. Check the station and its network.", True)

    @Slot(str)
    def output_error(self, message):
        self.alerts.emit("output-error", Alert("Output command", message, True), time.monotonic())

    def execute_power(self, action) -> None:
        if self.dry_run:
            self.desktop.notify("Power protection test", f"Dry run: Windows would {action}.")
            return
        try:
            power_action(action)
        except OSError:
            self.desktop.notify("Power protection", "Windows could not start the requested action.", True)

    @Slot(str)
    def preference(self, key: str) -> None:
        if key.startswith(("overlay/", "notifications/")):
            self.desktop.apply_options()
            if key == "overlay/visible":
                self.desktop.set_overlay_visible(self.settings.value(key, False, bool))
        elif key == "system/autostart":
            enabled = self.settings.value(key, False, bool)
            try:
                set_autostart(enabled)
            except OSError:
                self.settings.setValue(key, not enabled)
                self.window.settings_page.refresh_preference(key)
                self.window.show_notice("Could not update Windows autostart.")
        elif key.startswith("storage/"):
            self.monitor.update_history_policy()
        elif key.startswith("protection/"):
            self.change_protection(key)

    def change_protection(self, key):
        self.protection.cancel()
        if key in self._accepted_power:
            real_action = self.settings.value("protection/action", "notify", str) != "notify"
            enabled = self.settings.value("protection/enabled", False, bool)
            if real_action and enabled:
                self._protection_edit = True
                try:
                    decision = QMessageBox.warning(
                        self.window, "Allow Windows power action?",
                        "During a critical discharge WattWatch can hibernate or shut down this PC. "
                        "This may interrupt unsaved work. Confirm you want this behavior on this computer.",
                        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                        QMessageBox.StandardButton.Cancel,
                    )
                finally:
                    self._protection_edit = False
                if decision != QMessageBox.StandardButton.Yes:
                    self.settings.setValue(key, self._accepted_power[key])
                    self.window.settings_page.refresh_preference(key)
                    return
                if self.device:
                    self.settings.setValue("protection/host", self.device.host)
            previous = self._accepted_power[key]
            self._accepted_power[key] = self.settings.value(key, previous, type(previous))
        self.protection.latched = False

    @Slot(str)
    def action(self, name: str) -> None:
        if name == "overlay-reset":
            self.desktop.overlay.reset_position()
        elif name == "notification-test":
            self.desktop.notify("WattWatch", "This is a test notification.")
        elif name == "device-setup":
            self.setup()
        elif name == "device-test":
            if self.device:
                self.reconnect()
            else:
                self.setup()
        elif name in ("export-history", "export-summary", "export-range", "history-clear"):
            self.storage_action(name)

    def storage_action(self, name: str) -> None:
        if self.history is None:
            self.window.show_notice("Local telemetry history is unavailable.")
            return
        try:
            if name == "history-clear":
                button = QMessageBox.warning(
                    self.window, "Clear local history?", "Permanently remove the recorded telemetry?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                    QMessageBox.StandardButton.Cancel,
                )
                if button == QMessageBox.StandardButton.Yes:
                    self.history.clear()
                    self.window.analytics_page.refresh()
                return
            destination, _ = QFileDialog.getSaveFileName(self.window, "Export telemetry", "wattwatch.csv", "CSV (*.csv)")
            if destination:
                end = time.time()
                start = end - self.window.analytics_page.range_choice.currentData() if name == "export-range" else 0
                self.history.export_csv(Path(destination), start, end, statistics=name == "export-summary")
                self.desktop.notify("CSV export", "WattWatch saved the export.")
        except (OSError, sqlite3.Error, ValueError):
            self.window.show_notice("Could not complete the history operation.")
        finally:
            self.update_storage_size()

    def update_storage_size(self) -> None:
        if self.history:
            try:
                size = self.history.size_bytes / 1024
            except OSError:
                return
            self.window.settings_page.storage_size.setText(f"Local SQLite database: {size:,.1f} KiB")

    def stop(self) -> None:
        self.protection.cancel()
        self.desktop.close()
        self.monitor.shutdown()
