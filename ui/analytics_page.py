import sqlite3
import time

from PySide6.QtCore import QTimer, Slot
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from history.statistics import summarize
from history.store import HistoryStore, MAX_SAMPLE_GAP, Sample
from ui.charts import TelemetryChart
from ui.overview import UNKNOWN, format_duration
from ui.styles import Theme


RANGES = (
    ("Last 15 minutes", 900),
    ("Last hour", 3600),
    ("Last 24 hours", 86400),
    ("Last 7 days", 604800),
)


def value_with_unit(value: float | None, unit: str) -> str:
    return UNKNOWN if value is None else f"{value:.1f} {unit}"


def energy_text(value: float | None) -> str:
    if value is None:
        return UNKNOWN
    return f"≈ {value:.1f} Wh · {value / 1000:.3f} kWh"


def elapsed_text(seconds: float | None) -> str:
    if seconds is None:
        return UNKNOWN
    if seconds < 60:
        return f"{int(seconds)} s"
    return format_duration(int(seconds // 60), station_limit=False)


class AnalyticsPage(QWidget):
    def __init__(self, store: HistoryStore | None):
        super().__init__()
        self.store = store
        self.session_started: float | None = None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 18, 16, 0)
        outer.setSpacing(9)

        header = QHBoxLayout()
        header.addWidget(QLabel("Analytics", objectName="pageTitle"), 1)
        self.range_choice = QComboBox()
        self.range_choice.setAccessibleName("Telemetry time range")
        for label, seconds in RANGES:
            self.range_choice.addItem(label, seconds)
        header.addWidget(self.range_choice)
        outer.addLayout(header)

        self.detail = QLabel("Local telemetry history", objectName="pageDetail", wordWrap=True)
        outer.addWidget(self.detail)
        scroll = QScrollArea(widgetResizable=True)
        outer.addWidget(scroll, 1)
        content = QWidget()
        scroll.setWidget(content)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 3, 16)
        layout.setSpacing(10)

        self.charts = (
            TelemetryChart("Battery level", (("battery", "Battery", "gold"),), "%"),
            TelemetryChart(
                "Input and output power",
                (("input_w", "Input", "teal"), ("output_w", "Output", "gold")),
                "W",
            ),
            TelemetryChart("Station temperature", (("temperature", "Temperature", "blue"),), "°C"),
            TelemetryChart("Charging and discharging"),
        )
        for chart in self.charts:
            panel = QFrame(objectName="panel")
            panel_layout = QVBoxLayout(panel)
            panel_layout.setContentsMargins(7, 8, 7, 7)
            panel_layout.addWidget(chart)
            layout.addWidget(panel)

        layout.addWidget(QLabel("PERIOD SUMMARY", objectName="sectionTitle"))
        captions = {
            "output_average": "Average output",
            "output_peak": "Peak output",
            "input_average": "Average input",
            "max_temperature": "Max temperature",
            "output_wh": "Estimated energy used",
            "input_wh": "Estimated energy received",
            "battery_change": "Battery change",
            "connection": "Current monitoring session",
            "charging_seconds": "Observed charging",
            "discharging_seconds": "Observed discharging",
        }
        self.summary: dict[str, QLabel] = {}
        grid = QGridLayout()
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        for index, (key, caption) in enumerate(captions.items()):
            card = QFrame(objectName="panel")
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(10, 8, 10, 8)
            card_layout.addWidget(QLabel(caption, objectName="pageDetail", wordWrap=True))
            value = QLabel(UNKNOWN, objectName="summaryValue", wordWrap=True)
            card_layout.addWidget(value)
            self.summary[key] = value
            grid.addWidget(card, index // 2, index % 2)
        layout.addLayout(grid)

        note = QLabel(
            "Energy is estimated by integrating the observed power. Charging and discharging "
            "use battery changes or net power. Gaps are excluded.",
            objectName="pageDetail",
            wordWrap=True,
        )
        layout.addWidget(note)
        layout.addStretch()

        self.range_choice.currentIndexChanged.connect(self.refresh)
        self.refresh_timer = QTimer(self, interval=30000)
        self.refresh_timer.timeout.connect(self.refresh)
        self.session_timer = QTimer(self, interval=1000)
        self.session_timer.timeout.connect(self.refresh_session)

    def set_active(self, active: bool) -> None:
        if active:
            self.refresh()
            self.refresh_timer.start()
            self.session_timer.start()
        else:
            self.refresh_timer.stop()
            self.session_timer.stop()

    def set_connection(self, online: bool) -> None:
        self.session_started = time.monotonic() if online else None
        self.refresh_session()

    def set_theme(self, theme: Theme) -> None:
        for chart in self.charts:
            chart.set_theme(theme)

    @Slot()
    def refresh(self) -> None:
        end = time.time()
        start = end - self.range_choice.currentData()
        samples: list[Sample] = []
        status = "History is unavailable."
        if self.store is not None:
            try:
                samples = self.store.between(start - MAX_SAMPLE_GAP, end)
            except sqlite3.Error:
                status = "Unable to load local history."
            else:
                status = (
                    "Local history · one sample about every 30 seconds"
                    if any(sample.timestamp >= start for sample in samples)
                    else "No telemetry recorded in this period."
                )
        self.detail.setText(status)
        for chart in self.charts:
            chart.set_samples(samples, start, end)

        stats = summarize(samples, start, end)
        for key, unit in (
            ("output_average", "W"), ("output_peak", "W"),
            ("input_average", "W"), ("max_temperature", "°C"),
        ):
            self.summary[key].setText(value_with_unit(getattr(stats, key), unit))
        for key in ("output_wh", "input_wh"):
            self.summary[key].setText(energy_text(getattr(stats, key)))
        for key in ("charging_seconds", "discharging_seconds"):
            self.summary[key].setText(elapsed_text(getattr(stats, key)))
        change = stats.battery_change
        self.summary["battery_change"].setText(UNKNOWN if change is None else f"{change:+g} pp")
        self.refresh_session()

    @Slot()
    def refresh_session(self) -> None:
        seconds = None if self.session_started is None else time.monotonic() - self.session_started
        self.summary["connection"].setText(elapsed_text(seconds))
