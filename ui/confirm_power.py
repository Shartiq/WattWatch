from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QLabel,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)


def confirm_ac_off(parent: QWidget) -> bool:
    dialog = QDialog(parent)
    dialog.setWindowTitle("Turn off AC output?")
    dialog.setMinimumWidth(325)
    layout = QVBoxLayout(dialog)

    warning = QLabel(
        "Turning off AC can instantly cut power to this computer and other connected "
        "devices. Unsaved work may be lost.",
        objectName="dangerText",
        wordWrap=True,
    )
    acknowledgment = QCheckBox("I have backup power or accept a power cut")
    detail = QLabel(
        "My computer has another power source or a UPS, or I accept that it may turn off now.",
        wordWrap=True,
    )
    instruction = QLabel("Type AC OFF to enable the confirmation button.")
    typed = QLineEdit(placeholderText="AC OFF")
    typed.setAccessibleName("Type AC OFF")
    actions = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
    confirm = actions.addButton("Turn off AC", QDialogButtonBox.ButtonRole.DestructiveRole)
    confirm.setObjectName("dangerButton")
    confirm.setEnabled(False)
    actions.button(QDialogButtonBox.StandardButton.Cancel).setDefault(True)
    confirm.clicked.connect(dialog.accept)
    actions.rejected.connect(dialog.reject)

    def check_confirmation() -> None:
        confirm.setEnabled(acknowledgment.isChecked() and typed.text().strip() == "AC OFF")

    acknowledgment.toggled.connect(check_confirmation)
    typed.textChanged.connect(check_confirmation)
    for widget in (warning, acknowledgment, detail, instruction, typed, actions):
        layout.addWidget(widget)
    return dialog.exec() == QDialog.DialogCode.Accepted
