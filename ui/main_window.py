from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QLabel,
    QVBoxLayout,
    QHBoxLayout,
    QProgressBar,
    QGridLayout,
    QStackedWidget
)

from PySide6.QtCore import Qt, Slot


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.loading_label: QLabel
        self.loading_page: QWidget
        self.loading_bar: QProgressBar
        self.dashboard_page: QWidget

        self.title_label: QLabel
        self.status_label: QLabel
        self.battery_label: QLabel
        self.battery_bar: QProgressBar

        self.input_label: QLabel
        self.output_label: QLabel
        self.remaining_label: QLabel
        self.charging_time_label: QLabel
        self.temperature_label: QLabel

        self.ac_label: QLabel
        self.usb_label: QLabel
        self.dc_label: QLabel

        self.setWindowTitle("WattWatch")
        self.setMinimumSize(420, 500)

        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)

        self.setup_loading_page()

        self.setup_ui()

    def setup_ui(self) -> None:
        central_widget = QWidget()
        self.dashboard_page = central_widget
        self.stack.addWidget(self.dashboard_page)

        layout = QVBoxLayout(central_widget)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        self.title_label = QLabel("WattWatch")
        self.status_label = QLabel("Disconnected")

        header_layout = QHBoxLayout()
        header_layout.addWidget(self.title_label)
        header_layout.addStretch()
        header_layout.addWidget(self.status_label)

        layout.addLayout(header_layout)

        self.battery_label = QLabel("--%")
        self.battery_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.battery_bar = QProgressBar()
        self.battery_bar.setRange(0, 100)
        self.battery_bar.setValue(0)
        self.battery_bar.setTextVisible(False)

        layout.addWidget(self.battery_label)
        layout.addWidget(self.battery_bar)

        self.input_label = QLabel("-- W")
        self.output_label = QLabel("-- W")
        self.remaining_label = QLabel("--")
        self.charging_time_label = QLabel("--")
        self.temperature_label = QLabel("-- °C")

        metrics_layout = QGridLayout()
        metrics_layout.setSpacing(12)

        metrics_layout.addWidget(QLabel("Input power"), 0, 0)
        metrics_layout.addWidget(QLabel("Output power"), 1, 0)
        metrics_layout.addWidget(QLabel("Remaining time"), 2, 0)
        metrics_layout.addWidget(QLabel("Charging time"), 3, 0)
        metrics_layout.addWidget(QLabel("Temperature"), 4, 0)

        metrics_layout.addWidget(self.input_label, 0, 1)
        metrics_layout.addWidget(self.output_label, 1, 1)
        metrics_layout.addWidget(self.remaining_label, 2, 1)
        metrics_layout.addWidget(self.charging_time_label, 3, 1)
        metrics_layout.addWidget(self.temperature_label, 4, 1)

        self.ac_label = QLabel("AC: --")
        self.usb_label = QLabel("USB: --")
        self.dc_label = QLabel("DC: --")

        layout.addLayout(metrics_layout)

        outputs_layout = QHBoxLayout()
        outputs_layout.setContentsMargins(0, 0, 0, 0)
        outputs_layout.setSpacing(12)

        for label in (self.ac_label, self.usb_label, self.dc_label):
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            outputs_layout.addWidget(label, 1)

        layout.addLayout(outputs_layout)
        layout.addStretch()

    def setup_loading_page(self) -> None:
        self.loading_page = QWidget()

        layout = QVBoxLayout(self.loading_page)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.setSpacing(16)

        title = QLabel("WattWatch")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 28px; font-weight: bold;")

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

    @Slot(dict)
    def update_data(self, changes: dict[str, object]) -> None:
        battery = changes.get("battery_pct")

        if type(battery) is int:
            self.battery_label.setText(f"{battery}%")
            self.battery_bar.setValue(battery)

            self.stack.setCurrentWidget(self.dashboard_page)

        metrics = {
            "total_input_power": (self.input_label, "W"),
            "total_output_power": (self.output_label, "W"),
            "remain_time": (self.remaining_label, "min"),
            "remain_charging_time": (self.charging_time_label, "min"),
            "temperature": (self.temperature_label, "°C")
        }

        for key, (label, unit) in metrics.items():
            value = changes.get(key)

            if isinstance(value, (int, float)) and not isinstance(value, bool):
                label.setText(f"{value} {unit}")

        outputs = {
            "ac_switch": (self.ac_label, "AC"),
            "usb_switch": (self.usb_label, "USB"),
            "dc_switch": (self.dc_label, "DC")
        }

        for key, (label, name) in outputs.items():
            value = changes.get(key)

            if isinstance(value, bool):
                state = "ON" if value else "OFF"
                label.setText(f"{name}: {state}")

    @Slot(str)
    def update_status(self, status: str) -> None:
        self.status_label.setText(status.capitalize())

        messages = {
            "connecting": "Connecting to station...",
            "connected": "Receiving telemetry...",
            "reconnecting": "Connection lost. Reconnecting...",
            "disconnected": "Station disconnected."
        }

        if status in messages:
            self.loading_label.setText(messages[status])

        if status in ("connecting", "reconnecting", "disconnected"):
            self.reset_data()
            self.stack.setCurrentWidget(self.loading_page)

    def reset_data(self) -> None:
        self.battery_label.setText("--%")
        self.battery_bar.setValue(0)

        self.input_label.setText("-- W")
        self.output_label.setText("-- W")
        self.remaining_label.setText("--")
        self.charging_time_label.setText("--")
        self.temperature_label.setText("-- °C")

        self.ac_label.setText("AC: --")
        self.usb_label.setText("USB: --")
        self.dc_label.setText("DC: --")
