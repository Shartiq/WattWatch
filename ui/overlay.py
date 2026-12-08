from PySide6.QtCore import QPoint, QRect, QSettings, Qt
from PySide6.QtGui import QCursor, QGuiApplication
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QProgressBar, QVBoxLayout

from models.live_telemetry import Snapshot, UNKNOWN, duration
from ui.styles import Theme, stylesheet


METRICS = {"time": "Remaining", "power": "Output", "status": "Connection", "activity": "Activity"}


def visible_position(position: QPoint, size, available: list[QRect]) -> QPoint:
    if not available:
        return position
    target = next((r for r in available if r.contains(position)), None)
    if target is None:
        target = min(available, key=lambda r: (r.center() - position).manhattanLength())
    return QPoint(
        max(target.left(), min(position.x(), target.right() - size.width() + 1)),
        max(target.top(), min(position.y(), target.bottom() - size.height() + 1)),
    )


class Overlay(QFrame):
    def __init__(self, settings: QSettings):
        super().__init__(objectName="panel")
        self.settings = settings
        self._drag: QPoint | None = None
        self.setWindowTitle("WattWatch Overlay")
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setMinimumWidth(218)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 9, 12, 9)
        layout.setSpacing(4)
        row = QHBoxLayout()
        row.addWidget(QLabel("WattWatch", objectName="sectionTitle"))
        self.battery = QLabel(UNKNOWN, objectName="summaryValue")
        row.addWidget(self.battery, alignment=Qt.AlignmentFlag.AlignRight)
        layout.addLayout(row)
        self.bar = QProgressBar(textVisible=False)
        self.bar.setRange(0, 100)
        layout.addWidget(self.bar)
        self.lines = {}
        for key in METRICS:
            label = QLabel(objectName="pageDetail")
            self.lines[key] = label
            layout.addWidget(label)
        for child in self.findChildren(QLabel) + [self.bar]:
            child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        QGuiApplication.instance().screenAdded.connect(self._watch_screen)
        QGuiApplication.instance().screenRemoved.connect(self._fit_position)
        for screen in QGuiApplication.screens():
            self._watch_screen(screen)
        self.apply_options(can_recover=True)
        self.reset_position() if not settings.contains("overlay/position") else self.move(
            settings.value("overlay/position", type=QPoint)
        )
        self._fit_position()

    def _watch_screen(self, screen) -> None:
        screen.availableGeometryChanged.connect(self._fit_position)
        self._fit_position()

    def apply_options(self, can_recover: bool) -> None:
        was_visible, position = self.isVisible(), self.pos()
        flags = Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
        if self.settings.value("overlay/on_top", True, bool):
            flags |= Qt.WindowType.WindowStaysOnTopHint
        if can_recover and self.settings.value("overlay/click_through", False, bool):
            flags |= Qt.WindowType.WindowTransparentForInput
        if self.windowFlags() != flags:
            self.setWindowFlags(flags)
            self.move(position)
            if was_visible:
                self.show()
        self.setWindowOpacity(max(30, min(100, self.settings.value("overlay/opacity", 95, int))) / 100)
        expanded = self.settings.value("overlay/expanded", False, bool)
        show_battery = self.settings.value("overlay/metric/battery", True, bool)
        self.battery.setVisible(show_battery)
        self.bar.setVisible(show_battery)
        for key, label in self.lines.items():
            label.setVisible(self.settings.value(f"overlay/metric/{key}", True, bool))
        self.layout().setSpacing(8 if expanded else 4)
        self.setMinimumWidth(248 if expanded else 218)
        self.adjustSize()
        self._fit_position()

    def set_theme(self, theme: Theme) -> None:
        self.setStyleSheet(stylesheet(theme))

    def refresh(self, data: Snapshot) -> None:
        battery = data.battery
        self.battery.setText(UNKNOWN if battery is None else f"{battery}%")
        self.bar.setValue(battery or 0)
        remaining = data.estimate("remain_time")
        content = {
            "time": duration(remaining) if remaining is not None else UNKNOWN,
            "power": data.text("total_output_power", " W"),
            "status": data.status.capitalize(),
            "activity": (data.activity or UNKNOWN).capitalize(),
        }
        for key, label in self.lines.items():
            if self.settings.value("overlay/expanded", False, bool):
                label.setText(f"{METRICS[key]}  ·  {content[key]}")
            else:
                label.setText(content[key] if key in ("status", "activity") else f"{METRICS[key]}: {content[key]}")

    def reset_position(self) -> None:
        screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        if screen:
            area = screen.availableGeometry()
            self.move(area.right() - self.width() - 23, area.top() + 24)
            self.settings.setValue("overlay/position", self.pos())

    def _fit_position(self, *_args) -> None:
        self.move(visible_position(self.pos(), self.size(), [
            screen.availableGeometry() for screen in QGuiApplication.screens()
        ]))

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and not self.settings.value("overlay/locked", False, bool):
            self._drag = event.globalPosition().toPoint() - self.pos()
            event.accept()

    def mouseMoveEvent(self, event) -> None:
        if self._drag is not None:
            self.move(event.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, event) -> None:
        if self._drag is not None:
            self._drag = None
            self._fit_position()
            self.settings.setValue("overlay/position", self.pos())
