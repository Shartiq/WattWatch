from collections.abc import Callable

from PySide6.QtCore import Qt, QThread, Signal, Slot
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QComboBox, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWizard, QWizardPage,
)

from core.device_setup import CredentialVault, Device, MODEL, discover, test_connection
from ui.overview import ICON_DIR
from ui.styles import Theme, stylesheet


class SetupJob(QThread):
    completed = Signal(object)

    def __init__(self, work: Callable, parent):
        super().__init__(parent)
        self.work = work

    def run(self):
        try:
            self.completed.emit((self.work(), ""))
        except (ValueError, OSError):
            self.completed.emit((None, "The operation could not finish. Check the local network and input."))


class SetupWizard(QWizard):
    def __init__(self, vault: CredentialVault, theme: Theme, current: Device | None = None, parent=None):
        super().__init__(parent)
        self.vault, self.device = vault, None
        self.job: SetupJob | None = None
        self._tested: Device | None = None
        self.setWindowTitle("WattWatch setup")
        self.setWizardStyle(QWizard.WizardStyle.ModernStyle)
        self.setPixmap(QWizard.WizardPixmap.LogoPixmap, QIcon(str(ICON_DIR / "wattwatch.svg")).pixmap(48, 48))
        self.setStyleSheet(stylesheet(theme))
        self.resize(460, 410)
        self.setButtonText(QWizard.WizardButton.NextButton, "Get Started")

        welcome = self.add_page("Welcome to WattWatch", (
            "Monitor your OUKITEL station over your local network. "
            "Setup needs the station address and its device key.",
        ))
        logo = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        logo.setPixmap(QIcon(str(ICON_DIR / "wattwatch.svg")).pixmap(84, 84))
        welcome.insertSpacing(0, 14)
        welcome.insertWidget(1, logo)
        welcome.insertSpacing(2, 14)

        device_page = self.add_page("Device setup", ("Connect the computer and station to the same LAN.",))
        model = QComboBox()
        model.addItem(MODEL)
        device_page.addWidget(model)
        self.address = QLineEdit(current.host if current else "", placeholderText="Station IP address or hostname")
        self.address.setAccessibleName("Station address")
        device_page.addWidget(self.address)
        self.discover_button = QPushButton("Find stations on my LAN")
        self.discover_button.clicked.connect(self.find_devices)
        device_page.addWidget(self.discover_button)
        self.results = QComboBox()
        self.results.hide()
        self.results.currentTextChanged.connect(lambda host: host and self.address.setText(host))
        device_page.addWidget(self.results)
        self.discovery_status = QLabel(wordWrap=True)
        device_page.addWidget(self.discovery_status)

        key_page = self.add_page("Authentication", (
            "Enter the device-specific authKey. WattWatch stores it in Windows Credential Manager.",
        ))
        self.key = QLineEdit(current.key if current else "", echoMode=QLineEdit.EchoMode.Password)
        self.key.setPlaceholderText("Device authKey")
        self.key.setAccessibleName("Device authKey")
        key_page.addWidget(self.key)
        help_link = QLabel(
            '<a href="https://github.com/bordeux/ha-oukitel-powerstation#how-it-works">Where to find the device key</a>',
            openExternalLinks=True,
        )
        key_page.addWidget(help_link)

        connection = self.add_page("Connection test", (
            "WattWatch checks TCP, authentication, and the first battery reading.",
        ))
        self.test_button = QPushButton("Test connection")
        self.test_button.clicked.connect(self.test)
        connection.addWidget(self.test_button)
        self.test_status = QLabel(wordWrap=True)
        connection.addWidget(self.test_status)
        self.connection_id = self.pageIds()[-1]
        self.add_page("Ready to monitor", ("Click Finish to open the dashboard and save this configuration.",))
        self.currentIdChanged.connect(self.update_buttons)
        self.address.textChanged.connect(self.reset_test)
        self.key.textChanged.connect(self.reset_test)

    def add_page(self, title, descriptions):
        page = QWizardPage(title=title)
        layout = QVBoxLayout(page)
        for description in descriptions:
            layout.addWidget(QLabel(description, wordWrap=True))
        self.addPage(page)
        return layout

    def candidate(self) -> Device:
        return Device(self.address.text().strip(), self.key.text().strip())

    def reset_test(self) -> None:
        self._tested = None
        self.update_buttons()

    def update_buttons(self) -> None:
        self.setButtonText(QWizard.WizardButton.NextButton, "Get Started" if self.currentId() == 0 else "Next")
        if self.currentId() == self.connection_id:
            self.button(QWizard.WizardButton.NextButton).setEnabled(self._tested == self.candidate())

    def launch(self, operation, result):
        if self.job:
            return
        self.job = SetupJob(operation, self)
        self._on_result = result
        self.job.completed.connect(self.job_result)
        self.job.finished.connect(self.job_done)
        self.button(QWizard.WizardButton.CancelButton).setEnabled(False)
        self.button(QWizard.WizardButton.BackButton).setEnabled(False)
        self.button(QWizard.WizardButton.NextButton).setEnabled(False)
        self.job.start()

    @Slot(object)
    def job_result(self, result):
        self._on_result(result)

    @Slot()
    def job_done(self):
        job, self.job = self.job, None
        job.deleteLater()
        for button in (QWizard.WizardButton.CancelButton, QWizard.WizardButton.BackButton, QWizard.WizardButton.NextButton):
            self.button(button).setEnabled(True)
        self.update_buttons()

    def find_devices(self):
        self.discover_button.setEnabled(False)
        self.discovery_status.setText("Looking for compatible stations on the LAN…")
        self.launch(discover, self.discovery_finished)

    def discovery_finished(self, result):
        hosts, error = result
        self.discover_button.setEnabled(True)
        self.results.clear()
        self.results.addItems(hosts or [])
        self.results.setVisible(bool(hosts))
        self.discovery_status.setText(error or (
            "Select a station above." if hosts else "No replies. Enter the station address manually."
        ))

    def test(self):
        device = self.candidate()
        try:
            device.validate()
        except ValueError as error:
            self.test_status.setText(str(error))
            return
        self.test_status.setText("Connecting and waiting for a battery reading…")
        self.test_button.setEnabled(False)
        self.launch(lambda: test_connection(device), lambda result: self.test_finished(result, device))

    def test_finished(self, result, device):
        issue, error = result
        self.test_button.setEnabled(True)
        if issue or error:
            self.test_status.setText(error or issue)
        else:
            self._tested = device
            self.test_status.setText("Connected. Authentication and the first battery reading succeeded.")

    def validateCurrentPage(self):
        if self.job is not None:
            return False
        if self.currentId() == self.connection_id:
            return self._tested == self.candidate()
        return super().validateCurrentPage()

    def reject(self):
        if self.job is None:
            super().reject()

    def accept(self):
        if self._tested != self.candidate():
            return
        try:
            self.vault.save(self._tested)
        except OSError:
            self.back()
            self.test_status.setText("Could not save to Windows Credential Manager. Check access and try again.")
            return
        self.device = self._tested
        super().accept()
