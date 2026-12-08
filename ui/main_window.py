from PySide6.QtCore import QSettings, Qt, Signal, Slot
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtWidgets import (
    QButtonGroup,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app_info import APP_NAME, DEVELOPER
from history.store import HistoryStore
from ui.analytics_page import AnalyticsPage
from ui.overview import ICON_DIR, OverviewPage
from ui.settings_page import SettingsPage
from ui.styles import DARK, LIGHT, stylesheet


class MainWindow(QMainWindow):
    theme_changed = Signal(object)
    window_closed = Signal()

    def __init__(self, history: HistoryStore | None = None, settings: QSettings | None = None):
        super().__init__()
        self.close_to_tray = lambda: False
        self.tray_exit = False
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(QIcon(str(ICON_DIR / "wattwatch.svg")))
        self.setMinimumSize(400, 760)
        self.resize(532, 886)

        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.pages = QStackedWidget()
        self.overview_stack = QStackedWidget()
        self.loading_page = self.create_loading_page()
        self.overview = OverviewPage()
        self.overview_view = QScrollArea(widgetResizable=True)
        self.overview_view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.overview_view.setWidget(self.overview)
        self.overview_stack.addWidget(self.loading_page)
        self.overview_stack.addWidget(self.overview_view)
        self.analytics_page = AnalyticsPage(history)
        self.settings_page = SettingsPage(
            settings if settings is not None else QSettings(DEVELOPER, APP_NAME)
        )
        self.notice = QLabel(objectName="notice", wordWrap=True)
        self.notice.hide()
        self.overview.output_error.connect(self.show_notice)
        self.overview.output_requested.connect(self.notice.hide)

        navigation = QWidget(objectName="navigation")
        row = QHBoxLayout(navigation)
        row.setContentsMargins(16, 8, 16, 8)
        row.setSpacing(8)
        self.tabs = QButtonGroup(self)
        self.tabs.setExclusive(True)
        for index, (title, page) in enumerate((
            ("Overview", self.overview_stack),
            ("Analytics", self.analytics_page),
            ("Settings", self.settings_page),
        )):
            self.pages.addWidget(page)
            button = QPushButton(title, checkable=True, objectName="navTab")
            button.setChecked(index == 0)
            self.tabs.addButton(button, index)
            row.addWidget(button, 1)
        self.tabs.idClicked.connect(self.pages.setCurrentIndex)
        self.pages.currentChanged.connect(self.update_active_page)

        layout.addWidget(navigation)
        layout.addWidget(self.notice)
        layout.addWidget(self.pages, 1)
        self.settings_page.appearance_changed.connect(self.apply_theme)
        QGuiApplication.styleHints().colorSchemeChanged.connect(self.apply_theme)
        self.apply_theme()

    @Slot(int)
    def update_active_page(self, _index: int) -> None:
        self.analytics_page.set_active(self.pages.currentWidget() is self.analytics_page)

    @Slot()
    def apply_theme(self) -> None:
        appearance = self.settings_page.appearance
        light = appearance == "light" or (
            appearance == "system" and QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Light
        )
        theme = self.theme = LIGHT if light else DARK
        self.setStyleSheet(stylesheet(theme))
        self.overview.set_icon_color(theme.muted)
        self.analytics_page.set_theme(theme)
        self.settings_page.set_theme(theme)
        self.theme_changed.emit(theme)

    def closeEvent(self, event) -> None:
        if not self.tray_exit and self.close_to_tray():
            event.ignore()
            self.hide()
        else:
            super().closeEvent(event)
            if event.isAccepted():
                self.window_closed.emit()

    def create_loading_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.setSpacing(16)

        title = QLabel(APP_NAME, objectName="loadingTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.loading_label = QLabel("Connecting to station...", objectName="loadingLabel")
        self.loading_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        bar = QProgressBar(textVisible=False)
        bar.setRange(0, 0)
        bar.setFixedHeight(8)

        layout.addStretch()
        layout.addWidget(title)
        layout.addWidget(self.loading_label)
        layout.addWidget(bar)
        layout.addStretch()
        return page

    @Slot(dict)
    def update_data(self, changes: dict[str, object]) -> None:
        self.overview.update_data(changes)
        if type(changes.get("battery_pct")) is int:
            self.overview_stack.setCurrentWidget(self.overview_view)

    @Slot(dict, float, float)
    def observe_telemetry(self, fields: dict[str, object], observed_at: float, _unix: float) -> None:
        self.overview.observe_outputs(fields, observed_at)

    @Slot(str)
    def show_notice(self, text: str) -> None:
        self.notice.setText(text)
        self.notice.show()

    @Slot(str)
    def update_status(self, status: str) -> None:
        self.overview.set_dashboard_status(status)
        self.analytics_page.set_connection(status == "connected")
        messages = {
            "connecting": "Connecting to station...",
            "connected": "Receiving telemetry...",
            "reconnecting": "Connection lost. Reconnecting...",
            "disconnected": "Station disconnected.",
        }
        if status in messages:
            self.loading_label.setText(messages[status])
        if status in ("connecting", "reconnecting", "disconnected"):
            self.overview.reset_data()
            self.overview_stack.setCurrentWidget(self.loading_page)
