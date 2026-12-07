from pathlib import Path

from PySide6.QtCore import QSize, Qt, Slot
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QProgressBar,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ui.styles import MAIN_STYLE


ICON_DIR = Path(__file__).resolve().parent / "icons"
UNKNOWN = "—"
TIME_LIMIT_MINUTES = 99 * 60
TIME_LIMIT_TOOLTIP = "The station reports its 99-hour limit. Actual time is unknown."


def format_duration(minutes: int) -> str:
    if minutes == TIME_LIMIT_MINUTES:
        return "99 h+"
    hours, remainder = divmod(minutes, 60)
    if not hours:
        return f"{remainder} min"
    if not remainder:
        return f"{hours} h"
    return f"{hours} h {remainder} min"


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("WattWatch")
        self.setWindowIcon(QIcon(str(ICON_DIR / "wattwatch.svg")))
        self.setMinimumSize(400, 720)
        self.resize(532, 846)

        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)

        self.setup_loading_page()
        self.setup_ui()
        self.setStyleSheet(MAIN_STYLE)

    def setup_ui(self) -> None:
        self.dashboard_page = QWidget(objectName="dashboardPage")
        self.stack.addWidget(self.dashboard_page)

        layout = QVBoxLayout(self.dashboard_page)
        layout.setContentsMargins(16, 18, 16, 14)
        layout.setSpacing(0)

        self.title_label = QLabel("WattWatch", objectName="titleLabel")
        station_label = QLabel("OUKITEL P2001E Plus", objectName="stationLabel")
        identity = QVBoxLayout()
        identity.setSpacing(4)
        identity.addWidget(self.title_label)
        identity.addWidget(station_label)

        self.status_label = QLabel(objectName="statusLabel")
        self.set_dashboard_status("disconnected")
        header = QHBoxLayout()
        header.addLayout(identity)
        header.addStretch()
        header.addWidget(self.status_label)
        layout.addLayout(header)
        layout.addSpacing(20)
        layout.addWidget(self.divider())
        layout.addStretch(1)

        battery_caption = QLabel("BATTERY LEVEL", objectName="batteryCaption")
        battery_caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.battery_label = QLabel(f"{UNKNOWN}%", objectName="batteryLabel")
        self.battery_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.battery_bar = QProgressBar(objectName="batteryBar")
        self.battery_bar.setRange(0, 100)
        self.battery_bar.setValue(0)
        self.battery_bar.setTextVisible(False)
        self.battery_detail = QLabel(objectName="batteryDetail")
        self.battery_detail.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addSpacing(14)
        layout.addWidget(battery_caption)
        layout.addSpacing(2)
        layout.addWidget(self.battery_label)
        layout.addSpacing(8)
        layout.addWidget(self.battery_bar)
        layout.addSpacing(7)
        layout.addWidget(self.battery_detail)
        layout.addSpacing(18)
        layout.addStretch(2)

        self.add_section_header(layout, "POWER & TELEMETRY")
        layout.addSpacing(17)

        self.input_label = QLabel(f"{UNKNOWN} W")
        self.output_label = QLabel(f"{UNKNOWN} W")
        self.remaining_label = QLabel(UNKNOWN)
        self.charging_time_label = QLabel(UNKNOWN)

        metrics = QGridLayout()
        metrics.setHorizontalSpacing(14)
        metrics.setVerticalSpacing(12)
        metrics.setColumnStretch(0, 1)
        metrics.setColumnStretch(1, 1)
        metrics.setRowStretch(0, 1)
        metrics.setRowStretch(1, 1)
        metrics.addWidget(self.metric_cell("Input power", "input", self.input_label), 0, 0)
        metrics.addWidget(self.metric_cell("Output power", "output", self.output_label), 0, 1)
        metrics.addWidget(self.metric_cell("Remaining time", "clock", self.remaining_label), 1, 0)
        metrics.addWidget(
            self.metric_cell("Charging time", "charging", self.charging_time_label), 1, 1
        )
        layout.addLayout(metrics, 8)
        layout.addSpacing(13)

        temperature_caption = QLabel("Temperature", objectName="metricCaption")
        self.temperature_label = QLabel(f"{UNKNOWN} °C", objectName="temperatureValue")
        temperature = QHBoxLayout()
        temperature.setSpacing(7)
        temperature.addStretch()
        temperature.addWidget(self.icon_label("temperature", 16))
        temperature.addWidget(temperature_caption)
        temperature.addWidget(self.temperature_label)
        temperature.addStretch()
        layout.addLayout(temperature)
        layout.addSpacing(20)
        layout.addStretch(2)

        self.add_section_header(layout, "POWER OUTPUTS")
        layout.addSpacing(13)
        self.ac_label = QLabel(UNKNOWN)
        self.usb_label = QLabel(UNKNOWN)
        self.dc_label = QLabel(UNKNOWN)

        outputs = QHBoxLayout()
        outputs.setSpacing(8)
        for name, label in (
            ("AC", self.ac_label),
            ("USB", self.usb_label),
            ("DC", self.dc_label),
        ):
            outputs.addWidget(self.output_cell(name, label), 1)
        layout.addLayout(outputs)
        layout.addSpacing(17)
        layout.addStretch(1)
        layout.addWidget(self.divider())
        layout.addSpacing(16)

        footer = QHBoxLayout()
        footer.addWidget(QLabel("Local connection", objectName="footerLabel"))
        footer.addStretch()
        footer.addWidget(QLabel("WattWatch Alpha", objectName="footerLabel"))
        layout.addLayout(footer)

    @staticmethod
    def divider() -> QFrame:
        line = QFrame(objectName="sectionDivider")
        line.setFixedHeight(1)
        return line

    def add_section_header(self, layout: QVBoxLayout, title: str) -> None:
        row = QHBoxLayout()
        row.setSpacing(12)
        row.addWidget(QLabel(title, objectName="sectionTitle"))
        row.addWidget(self.divider(), 1)
        layout.addLayout(row)

    @staticmethod
    def icon_label(name: str, size: int) -> QLabel:
        label = QLabel()
        icon = QIcon(str(ICON_DIR / f"{name}.svg"))
        label.setPixmap(icon.pixmap(QSize(size, size), label.devicePixelRatioF()))
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        return label

    def metric_cell(self, caption: str, icon: str, value_label: QLabel) -> QWidget:
        cell = QWidget(objectName="metricCell")
        cell.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        cell.setMinimumHeight(84)
        layout = QVBoxLayout(cell)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)

        caption_label = QLabel(caption, objectName="metricCaption")
        caption_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        value_label.setObjectName("metricValue")
        value_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addStretch()
        layout.addWidget(self.icon_label(icon, 18))
        layout.addWidget(value_label)
        layout.addWidget(caption_label)
        layout.addStretch()
        return cell

    def output_cell(self, name: str, value_label: QLabel) -> QFrame:
        card = QFrame(objectName="outputCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(8, 12, 8, 12)
        layout.setSpacing(6)

        caption = QLabel(name, objectName="outputCaption")
        caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        value_label.setObjectName("outputValue")
        value_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addWidget(self.icon_label(name.lower(), 21))
        layout.addWidget(caption)
        layout.addWidget(value_label)
        return card

    def setup_loading_page(self) -> None:
        self.loading_page = QWidget()

        layout = QVBoxLayout(self.loading_page)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.setSpacing(16)

        title = QLabel("WattWatch")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setObjectName("loadingTitle")

        self.loading_label = QLabel("Connecting to station...")
        self.loading_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.loading_bar = QProgressBar()
        self.loading_bar.setRange(0, 0)
        self.loading_bar.setTextVisible(False)
        self.loading_bar.setFixedHeight(8)

        layout.addStretch()
        layout.addWidget(title)
        layout.addWidget(self.loading_label)
        layout.addWidget(self.loading_bar)
        layout.addStretch()

        self.stack.addWidget(self.loading_page)
        self.stack.setCurrentWidget(self.loading_page)
        self.loading_label.setObjectName("loadingLabel")

    @Slot(dict)
    def update_data(self, changes: dict[str, object]) -> None:
        battery = changes.get("battery_pct")
        if type(battery) is int:
            self.battery_label.setText(f"{battery}%")
            self.battery_bar.setValue(battery)
            self.battery_detail.setText("Fully charged" if battery == 100 else "")
            self.stack.setCurrentWidget(self.dashboard_page)

        for key, label, unit in (
            ("total_input_power", self.input_label, "W"),
            ("total_output_power", self.output_label, "W"),
            ("temperature", self.temperature_label, "°C"),
        ):
            value = changes.get(key)
            if type(value) in (int, float):
                label.setText(f"{value} {unit}")

        for key, label in (
            ("remain_time", self.remaining_label),
            ("remain_charging_time", self.charging_time_label),
        ):
            minutes = changes.get(key)
            if type(minutes) is int and minutes >= 0:
                label.setText(format_duration(minutes))
                label.setToolTip(TIME_LIMIT_TOOLTIP if minutes == TIME_LIMIT_MINUTES else "")

        for key, label in (
            ("ac_switch", self.ac_label),
            ("usb_switch", self.usb_label),
            ("dc_switch", self.dc_label),
        ):
            value = changes.get(key)
            if isinstance(value, bool):
                self.set_output_state(label, value)

    @staticmethod
    def refresh_style(label: QLabel) -> None:
        label.style().unpolish(label)
        label.style().polish(label)
        label.update()

    def set_output_state(self, label: QLabel, enabled: bool | None) -> None:
        text = {True: "ON", False: "OFF", None: UNKNOWN}
        label.setText(text[enabled])
        label.setProperty("active", enabled is True)
        self.refresh_style(label)

    def set_dashboard_status(self, status: str) -> None:
        self.status_label.setText(f"●  {status.capitalize()}")
        self.status_label.setProperty("online", status == "connected")
        self.refresh_style(self.status_label)

    @Slot(str)
    def update_status(self, status: str) -> None:
        self.set_dashboard_status(status)

        messages = {
            "connecting": "Connecting to station...",
            "connected": "Receiving telemetry...",
            "reconnecting": "Connection lost. Reconnecting...",
            "disconnected": "Station disconnected.",
        }

        if status in messages:
            self.loading_label.setText(messages[status])

        if status in ("connecting", "reconnecting", "disconnected"):
            self.reset_data()
            self.stack.setCurrentWidget(self.loading_page)

    def reset_data(self) -> None:
        self.battery_label.setText(f"{UNKNOWN}%")
        self.battery_bar.setValue(0)
        self.battery_detail.clear()

        self.input_label.setText(f"{UNKNOWN} W")
        self.output_label.setText(f"{UNKNOWN} W")
        self.temperature_label.setText(f"{UNKNOWN} °C")

        for label in (self.remaining_label, self.charging_time_label):
            label.setText(UNKNOWN)
            label.setToolTip("")

        for label in (self.ac_label, self.usb_label, self.dc_label):
            self.set_output_state(label, None)
