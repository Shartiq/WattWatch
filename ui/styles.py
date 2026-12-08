from dataclasses import asdict, dataclass
from pathlib import Path
from string import Template


@dataclass(frozen=True, slots=True)
class Theme:
    background: str
    surface: str
    border: str
    text: str
    muted: str
    gold: str
    gold_fill: str
    gold_border: str
    hover: str
    selected: str
    connected: str
    danger: str
    danger_surface: str
    danger_button: str
    teal: str
    blue: str


DARK = Theme(
    background="#111318", surface="#1B1E25", border="#30343D",
    text="#F1F3F5", muted="#9AA1AC", gold="#E6C878", gold_fill="#D4B15A",
    gold_border="#A28950", hover="#242831", selected="#30291B",
    connected="#A3C5A4", danger="#F2AAA2", danger_surface="#312326",
    danger_button="#882F38", teal="#82D1BF", blue="#94AFE9",
)
LIGHT = Theme(
    background="#F8F7F3", surface="#FFFFFF", border="#D8D4C9",
    text="#22242B", muted="#585C65", gold="#765712", gold_fill="#C49B45",
    gold_border="#9C7933", hover="#F4F0E5", selected="#F1E6CB",
    connected="#306442", danger="#962C37", danger_surface="#FCE8E6",
    danger_button="#A73140", teal="#136F61", blue="#355E9E",
)

STYLE = Template("""
    QMainWindow, QWidget {
        background-color: $background;
        color: $text;
        font-family: "Segoe UI";
        font-size: 13px;
    }

    QLabel, QCheckBox { background-color: transparent; color: $text; }
    QCheckBox::indicator {
        width: 13px; height: 13px; border-radius: 3px;
        border: 1px solid $border; background-color: $background;
    }
    QCheckBox::indicator:checked {
        border-color: $gold_border; background-color: $selected; image: url("$check");
    }
    QCheckBox::indicator:hover { border-color: $gold_border; }
    QCheckBox:disabled { color: $muted; }
    QLabel#titleLabel, QLabel#pageTitle { font-size: 28px; font-weight: 700; }
    QLabel#stationLabel, QLabel#batteryDetail, QLabel#metricCaption, QLabel#footerLabel,
    QLabel#statusLabel, QLabel#outputValue, QLabel#pageDetail {
        color: $muted;
        font-size: 12px;
    }
    QLabel#statusLabel[online="true"] { color: $connected; }
    QLabel#sectionTitle { color: $gold; font-size: 12px; font-weight: 600; }
    QLabel#batteryCaption { color: $muted; font-size: 12px; font-weight: 600; }
    QLabel#batteryDetail { min-height: 17px; }
    QFrame#sectionDivider { border: none; background-color: $border; }
    QLabel#batteryLabel { color: $gold; font-size: 64px; font-weight: 700; }
    QLabel#metricValue { font-size: 28px; font-weight: 600; }
    QLabel#temperatureValue, QLabel#outputCaption {
        font-size: 14px;
        font-weight: 600;
    }
    QLabel#summaryValue { font-size: 17px; font-weight: 600; }
    QLabel#loadingTitle { color: $gold; font-size: 28px; font-weight: 700; }
    QLabel#loadingLabel { color: $muted; }
    QLabel#outputValue[active="true"] { color: $gold; }
    QLabel#notice, QLabel#dangerText { color: $danger; font-weight: 600; }
    QLabel#notice { background-color: $danger_surface; padding: 7px 16px; }

    QWidget#metricCell, QWidget#chartArea { background-color: transparent; }
    QWidget#navigation { background-color: $surface; border-bottom: 1px solid $border; }
    QFrame#panel, QPushButton#outputCard {
        border: 1px solid $border;
        border-radius: 12px;
        background-color: $surface;
    }
    QPushButton#outputCard[active="true"], QPushButton#outputCard[pending="true"] {
        border-color: $gold_border;
    }
    QPushButton#outputCard:enabled:hover, QPushButton#outputCard:enabled:focus {
        background-color: $hover;
        border-color: $gold_border;
    }
    QPushButton#outputCard:enabled:pressed { background-color: $selected; }
    QPushButton#navTab {
        color: $muted;
        background-color: transparent;
        border: 1px solid transparent;
        border-radius: 7px;
        padding: 6px 4px;
        font-weight: 600;
    }
    QPushButton#navTab:hover, QPushButton#navTab:focus { border-color: $gold_border; }
    QPushButton#navTab:checked { background-color: $selected; color: $gold; }
    QPushButton#dangerButton:enabled { color: #FFFFFF; background-color: $danger_button; }

    QComboBox, QSpinBox, QLineEdit, QPushButton#settingAction, QDialog QPushButton {
        background-color: $surface;
        color: $text;
        border: 1px solid $border;
        border-radius: 6px;
        padding: 5px 9px;
    }
    QComboBox:focus, QSpinBox:focus, QLineEdit:focus, QPushButton#settingAction:hover,
    QDialog QPushButton:focus {
        border-color: $gold_border;
    }
    QComboBox::drop-down { border: none; width: 20px; }
    QComboBox::down-arrow { image: url("$chevron"); width: 12px; height: 12px; }
    QSpinBox::up-button, QSpinBox::down-button { width: 19px; border: none; }
    QSpinBox::up-arrow { image: url("$chevron_up"); width: 11px; height: 11px; }
    QSpinBox::down-arrow { image: url("$chevron"); width: 11px; height: 11px; }
    QComboBox QAbstractItemView {
        background-color: $surface; color: $text;
        selection-background-color: $selected; selection-color: $text;
    }
    QDialog QPushButton:disabled { color: $muted; }
    QScrollArea { border: none; }
    QScrollBar:vertical { width: 8px; background-color: $background; margin: 0; }
    QScrollBar::handle:vertical {
        background-color: $border;
        border-radius: 3px;
        min-height: 30px;
    }
    QScrollBar::handle:vertical:hover { background-color: $gold_border; }
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }

    QProgressBar {
        min-height: 10px; max-height: 10px;
        border: none; border-radius: 5px; background-color: $border;
    }
    QProgressBar::chunk { border-radius: 5px; background-color: $gold_fill; }
    QProgressBar#batteryBar { min-height: 9px; max-height: 9px; border-radius: 4px; }
    QProgressBar#batteryBar::chunk { border-radius: 4px; }
""")


def stylesheet(theme: Theme) -> str:
    values = asdict(theme)
    icons = Path(__file__).with_name("icons").resolve()
    values.update({
        key: (icons / name).as_posix()
        for key, name in (("chevron", "chevron.svg"), ("chevron_up", "chevron-up.svg"), ("check", "check.svg"))
    })
    return STYLE.substitute(values)
