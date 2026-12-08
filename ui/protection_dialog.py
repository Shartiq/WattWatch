from math import ceil

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QDialog, QLabel, QPushButton, QVBoxLayout


class ProtectionDialog(QDialog):
    cancelled = Signal()

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("WattWatch · Power protection")
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)
        layout = QVBoxLayout(self)
        self.message = QLabel(wordWrap=True, objectName="dangerText")
        layout.addWidget(self.message)
        button = QPushButton("Cancel Windows action")
        button.clicked.connect(self.cancel)
        layout.addWidget(button)
        self.setMinimumWidth(320)

    def cancel(self):
        self.hide()
        self.cancelled.emit()

    def reject(self):
        self.cancel()

    def show_countdown(self, action, seconds):
        if not action:
            self.hide()
            return
        label = "hibernate" if action == "hibernate" else "shut down"
        self.message.setText(
            f"Windows will {label} in {ceil(seconds)} s due to critical station battery. "
            "Save your work, or cancel to keep the computer running."
        )
        if not self.isVisible():
            self.show()
            self.raise_()
