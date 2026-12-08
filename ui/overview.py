from pathlib import Path
import time

from PySide6.QtCore import QSize, Qt, QTimer, Signal, Slot
from PySide6.QtGui import QColor, QIcon, QPainter
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from core.output_control import FRESHNESS_SECONDS, WRITE_COOLDOWN, OutputRequest
from models.live_telemetry import Snapshot, duration
from app_info import VERSION
from ui.confirm_power import confirm_ac_off

ICON_DIR = Path(__file__).resolve().parent / "icons"
UNKNOWN = "—"
TIME_LIMIT_MINUTES = 99 * 60
TIME_LIMIT_TOOLTIP = "The station reports its 99-hour limit. Actual time is unknown."


def format_duration(minutes: int, *, station_limit: bool = True) -> str:
    return duration(minutes, station_limit=station_limit)


class OverviewPage(QWidget):
    output_requested = Signal(object)
    output_error = Signal(str)

    def __init__(self):
        super().__init__(objectName="dashboardPage")
        self.setMinimumHeight(725)
        self._online = False
        self._connection_generation = 0
        self._observed: dict[str, tuple[bool, float]] = {}
        self._pending: OutputRequest | None = None
        self._next_request_id = 0
        self._cooldown_until = 0.0
        self._icons: list[tuple[QLabel, QIcon, int]] = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 18, 16, 14)
        layout.setSpacing(0)

        self.title_label = QLabel("WattWatch", objectName="titleLabel")
        station_label = QLabel("OUKITEL P2001E Plus", objectName="stationLabel")
        identity = QVBoxLayout()
        identity.setSpacing(4)
        identity.addWidget(self.title_label)
        identity.addWidget(station_label)

        self.status_label = QLabel(objectName="statusLabel")
        self.status_label.setText("●  Disconnected")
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
        self._output_cards: dict[str, tuple[QPushButton, QLabel]] = {}
        for field, name, label in (
            ("ac_switch", "AC", self.ac_label),
            ("usb_switch", "USB", self.usb_label),
            ("dc_switch", "DC", self.dc_label),
        ):
            card = self.output_cell(name, label)
            card.clicked.connect(lambda _checked=False, key=field: self.request_toggle(key))
            self._output_cards[field] = card, label
            outputs.addWidget(card, 1)
        layout.addLayout(outputs)
        layout.addSpacing(17)
        layout.addStretch(1)
        layout.addWidget(self.divider())
        layout.addSpacing(16)

        footer = QHBoxLayout()
        self.output_activity = QLabel("Local connection", objectName="footerLabel")
        footer.addWidget(self.output_activity)
        footer.addStretch()
        footer.addWidget(QLabel(f"WattWatch {VERSION}", objectName="footerLabel"))
        layout.addLayout(footer)
        self.refresh_controls()
        self.control_timer = QTimer(self)
        self.control_timer.setInterval(500)
        self.control_timer.timeout.connect(self.refresh_controls)
        self.control_timer.start()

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

    def icon_label(self, name: str, size: int) -> QLabel:
        label = QLabel()
        icon = QIcon(str(ICON_DIR / f"{name}.svg"))
        label.setPixmap(icon.pixmap(QSize(size, size), label.devicePixelRatioF()))
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._icons.append((label, icon, size))
        return label

    def set_icon_color(self, color: str) -> None:
        for label, icon, size in self._icons:
            pixmap = icon.pixmap(QSize(size, size), label.devicePixelRatioF())
            if pixmap.isNull():
                continue
            painter = QPainter(pixmap)
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
            painter.fillRect(pixmap.rect(), QColor(color))
            painter.end()
            label.setPixmap(pixmap)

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

    def output_cell(self, name: str, value_label: QLabel) -> QPushButton:
        card = QPushButton(objectName="outputCard")
        card.setAccessibleName(f"Toggle {name} output")
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        card.setMinimumHeight(94)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(8, 12, 8, 12)
        layout.setSpacing(6)

        caption = QLabel(name, objectName="outputCaption")
        caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        value_label.setObjectName("outputValue")
        value_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        for label in (self.icon_label(name.lower(), 21), caption, value_label):
            label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            layout.addWidget(label)
        return card

    def observe_outputs(self, fields: dict[str, object], observed_at: float) -> None:
        if not self._online:
            return
        for field in self._output_cards:
            value = fields.get(field)
            if type(value) is bool:
                self._observed[field] = value, observed_at
        self.refresh_controls()

    def current_output(self, field: str) -> bool | None:
        observed = self._observed.get(field)
        if self._online and observed and time.monotonic() - observed[1] < FRESHNESS_SECONDS:
            return observed[0]
        return None

    def refresh_controls(self) -> None:
        activity = "Local connection"
        cooldown = time.monotonic() < self._cooldown_until
        for field, (card, label) in self._output_cards.items():
            pending = self._pending is not None and self._pending.field == field
            state = self.current_output(field)
            card.setEnabled(state is not None and self._pending is None and not cooldown)
            self.set_property(card, "pending", pending)
            self.set_property(card, "active", state is True)
            if field in self._observed:
                self.set_output_state(label, state)
            name = field.partition("_")[0].upper()
            if pending:
                hint = f"Waiting for the station to confirm the {name} change."
                activity = f"Awaiting {name} confirmation…"
            elif self._pending is not None:
                hint = "Wait for the pending output change."
            elif state is None:
                hint = f"Waiting for a current {name} reading."
            elif cooldown:
                hint = "Wait briefly before sending another output change."
            else:
                hint = f"Turn {'off' if state else 'on'} {name} output."
            card.setToolTip(hint)
            card.setAccessibleDescription(hint)
        self.output_activity.setText(activity)

    def request_toggle(self, field: str) -> None:
        initial_state = self.current_output(field)
        if self._pending is not None or initial_state is None or time.monotonic() < self._cooldown_until:
            return
        generation = self._connection_generation
        ac_off = field == "ac_switch" and initial_state is True
        if ac_off and not confirm_ac_off(self):
            return
        if self.current_output(field) is not initial_state or generation != self._connection_generation:
            self.output_error.emit("The connection or output state changed. Try again.")
            return

        self._next_request_id += 1
        now = time.monotonic()
        self._cooldown_until = now + WRITE_COOLDOWN
        self._pending = OutputRequest(
            self._next_request_id, field, initial_state, now, ac_off
        )
        self.refresh_controls()
        self.output_requested.emit(self._pending)

    @Slot(int, str)
    def finish_request(self, request_id: int, message: str) -> None:
        if self._pending is None or self._pending.request_id != request_id:
            return
        self._pending = None
        self.refresh_controls()
        if message:
            self.output_error.emit(message)

    def update_data(self, changes: dict[str, object]) -> None:
        battery = changes.get("battery_pct")
        if type(battery) is int:
            self.battery_label.setText(f"{battery}%")
            self.battery_bar.setValue(battery)
            self.battery_detail.setText("Fully charged" if battery == 100 else "")

        for key, label, unit in (
            ("total_input_power", self.input_label, "W"),
            ("total_output_power", self.output_label, "W"),
            ("temperature", self.temperature_label, "°C"),
        ):
            value = changes.get(key)
            if type(value) in (int, float):
                label.setText(f"{value} {unit}")

        for key, label in (
            ("ac_switch", self.ac_label),
            ("usb_switch", self.usb_label),
            ("dc_switch", self.dc_label),
        ):
            value = changes.get(key)
            if isinstance(value, bool):
                self.set_output_state(label, value)

    @Slot(object)
    def refresh_live(self, snapshot: Snapshot) -> None:
        percent = snapshot.battery
        self.battery_label.setText(UNKNOWN if percent is None else f"{percent}%")
        self.battery_bar.setValue(percent or 0)
        self.battery_detail.setText("Fully charged" if percent == 100 else "")
        for field, label, unit in (
            ("total_input_power", self.input_label, " W"),
            ("total_output_power", self.output_label, " W"),
            ("temperature", self.temperature_label, " °C"),
        ):
            label.setText(snapshot.text(field, unit))
        for field, label in (
            ("remain_time", self.remaining_label),
            ("remain_charging_time", self.charging_time_label),
        ):
            minutes = snapshot.estimate(field)
            label.setText(format_duration(minutes) if minutes is not None else UNKNOWN)
            label.setToolTip(TIME_LIMIT_TOOLTIP if minutes == TIME_LIMIT_MINUTES else "")

    @staticmethod
    def set_property(widget: QWidget, name: str, value: bool) -> None:
        if widget.property(name) != value:
            widget.setProperty(name, value)
            widget.style().unpolish(widget)
            widget.style().polish(widget)
            widget.update()

    def set_output_state(self, label: QLabel, enabled: bool | None) -> None:
        text = {True: "ON", False: "OFF", None: UNKNOWN}
        label.setText(text[enabled])
        self.set_property(label, "active", enabled is True)

    def set_dashboard_status(self, status: str) -> None:
        online = status == "connected"
        if self._online != online:
            self._connection_generation += 1
            self._online = online
        self.status_label.setText(f"●  {status.capitalize()}")
        self.set_property(self.status_label, "online", self._online)
        self.refresh_controls()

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

        self._observed.clear()
        if self._pending is not None:
            self._pending = None
            self.output_error.emit("Connection lost before confirmation. Check the station.")
        for card, label in self._output_cards.values():
            self.set_output_state(label, None)
            self.set_property(card, "active", False)
        self.refresh_controls()
