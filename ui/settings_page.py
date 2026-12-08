from PySide6.QtCore import QSettings, QSignalBlocker, Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFormLayout, QFrame, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QSpinBox, QVBoxLayout, QWidget,
)

from app_info import APP_NAME, DEVELOPER, PROTOCOL_REFERENCE, REPOSITORY, VERSION
from core.notifications import BATTERY_ALERTS
from ui.overlay import METRICS
from ui.styles import Theme


class SettingsPage(QWidget):
    appearance_changed = Signal()
    preference_changed = Signal(str)
    action_requested = Signal(str)

    def __init__(self, settings: QSettings):
        super().__init__()
        self.settings = settings
        self._options = {}
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 18, 16, 0)
        outer.addWidget(QLabel("Settings", objectName="pageTitle"))
        scroll = QScrollArea(widgetResizable=True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        outer.addWidget(scroll)
        root = QWidget()
        scroll.setWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(0, 0, 5, 16)
        layout.setSpacing(16)

        appearance = QFrame(objectName="panel")
        appearance_layout = QVBoxLayout(appearance)
        appearance_layout.setContentsMargins(14, 13, 14, 13)
        appearance_layout.addWidget(QLabel("APPEARANCE", objectName="sectionTitle"))

        self.theme = QComboBox()
        self.theme.setAccessibleName("Color theme")
        for name, value in (("Dark", "dark"), ("Light", "light"), ("System", "system")):
            self.theme.addItem(name, value)
        saved = settings.value("appearance/theme", "dark", str)
        self.theme.setCurrentIndex(max(0, self.theme.findData(saved)))
        self.theme.currentIndexChanged.connect(self.save_theme)
        appearance_layout.addWidget(self.theme)
        layout.addWidget(appearance)
        self.add_sections(layout)

        about = QFrame(objectName="panel")
        about_layout = QVBoxLayout(about)
        about_layout.setContentsMargins(14, 13, 14, 13)
        about_layout.setSpacing(9)
        about_layout.addWidget(QLabel("ABOUT WATTWATCH", objectName="sectionTitle"))
        about_layout.addWidget(QLabel(f"{APP_NAME} {VERSION}", objectName="summaryValue"))
        about_layout.addWidget(QLabel(f"Developed by {DEVELOPER}", objectName="pageDetail"))
        self._links: list[tuple[QLabel, str, str]] = []
        for caption, url in (
            ("GitHub repository", REPOSITORY),
            ("MIT License", f"{REPOSITORY}/blob/main/LICENSE"),
            ("Protocol reference · Oukitel Power Station integration", PROTOCOL_REFERENCE),
        ):
            link = QLabel(wordWrap=True)
            link.setTextFormat(Qt.TextFormat.RichText)
            link.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
            link.setOpenExternalLinks(True)
            about_layout.addWidget(link)
            self._links.append((link, caption, url))
        about_layout.addWidget(QLabel("Thank you for using WattWatch.", objectName="pageDetail"))
        layout.addWidget(about)
        layout.addStretch()

    @property
    def appearance(self) -> str:
        return self.theme.currentData()

    def save_theme(self) -> None:
        self.settings.setValue("appearance/theme", self.appearance)
        self.appearance_changed.emit()

    def set_theme(self, theme: Theme) -> None:
        for label, caption, url in self._links:
            label.setText(f'<a style="color: {theme.gold}" href="{url}">{caption}</a>')

    def refresh_preference(self, key: str) -> None:
        if key not in self._options:
            return
        widget, default = self._options[key]
        value = self.settings.value(key, default, type(default))
        with QSignalBlocker(widget):
            if isinstance(widget, QCheckBox):
                widget.setChecked(value)
            elif isinstance(widget, QComboBox):
                widget.setCurrentIndex(max(0, widget.findData(value)))
            else:
                widget.setValue(value)

    def save_preference(self, key: str, value) -> None:
        self.settings.setValue(key, value)
        self.preference_changed.emit(key)

    def check(self, form, text, key, default=False):
        box = QCheckBox(text)
        self._options[key] = box, default
        self.refresh_preference(key)
        box.toggled.connect(lambda value: self.save_preference(key, value))
        form.addRow(box)
        return box

    def combo(self, form, text, key, default, choices):
        box = QComboBox()
        for caption, value in choices:
            box.addItem(caption, value)
        self._options[key] = box, default
        self.refresh_preference(key)
        box.currentIndexChanged.connect(lambda _index: self.save_preference(key, box.currentData()))
        form.addRow(text, box)

    def number(self, form, text, key, default, bounds, suffix):
        box = QSpinBox(minimum=bounds[0], maximum=bounds[1], suffix=suffix, keyboardTracking=False)
        self._options[key] = box, default
        self.refresh_preference(key)
        box.valueChanged.connect(lambda value: self.save_preference(key, value))
        form.addRow(text, box)

    def button(self, text, action):
        button = QPushButton(text, objectName="settingAction")
        button.clicked.connect(lambda: self.action_requested.emit(action))
        return button

    def section(self, layout, title):
        panel = QFrame(objectName="panel")
        group = QVBoxLayout(panel)
        group.setContentsMargins(13, 12, 13, 12)
        group.addWidget(QLabel(title, objectName="sectionTitle"))
        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        form.setHorizontalSpacing(8)
        form.setVerticalSpacing(8)
        group.addLayout(form)
        layout.addWidget(panel)
        return form

    def add_sections(self, layout):
        overlay = self.section(layout, "OVERLAY")
        self.check(overlay, "Enable Overlay", "overlay/visible")
        self.combo(overlay, "Display mode", "overlay/expanded", False,
                   (("Compact", False), ("Expanded", True)))
        self.number(overlay, "Opacity", "overlay/opacity", 95, (30, 100), "%")
        self.check(overlay, "Always on Top", "overlay/on_top", True)
        self.check(overlay, "Lock position", "overlay/locked")
        self.check(overlay, "Click-through (requires tray)", "overlay/click_through")
        overlay.addRow(QLabel("Displayed metrics", objectName="pageDetail"))
        self.check(overlay, "Battery level and bar", "overlay/metric/battery", True)
        for key, label in METRICS.items():
            self.check(overlay, label, f"overlay/metric/{key}", True)
        overlay.addRow(self.button("Reset position", "overlay-reset"))

        notifications = self.section(layout, "NOTIFICATIONS")
        self.check(notifications, "Enable notifications", "notifications/enabled", True)
        for key, default, title in BATTERY_ALERTS:
            self.check(notifications, title, f"notifications/{key}/enabled", True)
            self.number(notifications, "Threshold", f"notifications/{key}/threshold", default, (1, 99), "%")
        self.check(notifications, "Charging changes and full battery", "notifications/charging", True)
        self.check(notifications, "Connection changes", "notifications/connection", True)
        self.check(notifications, "Temperature alert", "notifications/temperature")
        self.number(notifications, "My temperature threshold", "notifications/temperature_threshold", 50, (0, 100), " °C")
        notifications.addRow(self.button("Test notification", "notification-test"))

        system = self.section(layout, "SYSTEM")
        for label, key in (
            ("Start with Windows", "autostart"), ("Start minimized", "minimized"),
            ("Close to Tray", "close_to_tray"), ("Show Overlay on startup", "overlay_on_start"),
        ):
            self.check(system, label, f"system/{key}")

        device = self.section(layout, "DEVICE")
        self.device_info = QLabel("OUKITEL P2001E Plus", wordWrap=True)
        device.addRow(self.device_info)
        self.device_status = QLabel("Disconnected", objectName="pageDetail")
        device.addRow(self.device_status)
        device.addRow(self.button("Test connection", "device-test"))
        device.addRow(self.button("Reconfigure device", "device-setup"))

        storage = self.section(layout, "ANALYTICS & STORAGE")
        self.number(storage, "Record every", "storage/interval", 30, (10, 60), " s")
        self.combo(storage, "History retention", "storage/retention", 0,
                   (("Keep all", 0), ("7 days", 7), ("30 days", 30), ("90 days", 90), ("365 days", 365)))
        self.storage_size = QLabel("History unavailable", objectName="pageDetail")
        storage.addRow(self.storage_size)
        storage.addRow(self.button("Export history CSV", "export-history"))
        storage.addRow(self.button("Export summary CSV", "export-summary"))
        storage.addRow(self.button("Clear history…", "history-clear"))

        protection = self.section(layout, "POWER PROTECTION")
        warning = QLabel(
            "Optional Windows actions can interrupt your work. Check how this PC is powered. "
            "WattWatch cannot detect a UPS.", objectName="dangerText", wordWrap=True,
        )
        protection.addRow(warning)
        self.check(protection, "Enable protection on this PC", "protection/enabled")
        self.combo(protection, "Action", "protection/action", "notify",
                   (("Notify only", "notify"), ("Hibernate", "hibernate"), ("Shut down", "shutdown")))
        self.number(protection, "At or below", "protection/threshold", 5, (1, 25), "%")
        self.number(protection, "Countdown", "protection/countdown", 60, (30, 300), " s")
