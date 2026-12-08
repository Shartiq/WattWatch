from PySide6.QtCore import QSettings, Qt, Signal
from PySide6.QtWidgets import QComboBox, QFrame, QLabel, QVBoxLayout, QWidget

from app_info import APP_NAME, DEVELOPER, PROTOCOL_REFERENCE, REPOSITORY, VERSION
from ui.styles import Theme


class SettingsPage(QWidget):
    appearance_changed = Signal()

    def __init__(self, settings: QSettings):
        super().__init__()
        self.settings = settings
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 18, 16, 18)
        layout.setSpacing(16)

        layout.addWidget(QLabel("Settings", objectName="pageTitle"))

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
