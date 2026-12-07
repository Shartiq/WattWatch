MAIN_STYLE = """
    QMainWindow, QWidget {
        background-color: #101216;
        color: #F2F3F5;
        font-family: "Segoe UI";
        font-size: 13px;
    }

    QLabel {
        background-color: transparent;
        color: #E4E6EA;
    }

    QWidget#dashboardPage {
        background-color: #121419;
    }

    QWidget#metricCell {
        background-color: transparent;
    }

    QLabel#titleLabel {
        color: #F5F6F8;
        font-size: 28px;
        font-weight: 700;
    }

    QLabel#stationLabel, QLabel#batteryDetail, QLabel#metricCaption, QLabel#outputValue {
        color: #A7ADB9;
        font-size: 12px;
    }

    QLabel#batteryDetail {
        min-height: 17px;
    }

    QLabel#statusLabel, QLabel#footerLabel {
        color: #9299A7;
        font-size: 12px;
    }

    QLabel#statusLabel[online="true"] {
        color: #9BBE9F;
    }

    QLabel#sectionTitle, QLabel#batteryCaption {
        color: #D6B85B;
        font-size: 12px;
        font-weight: 600;
    }

    QLabel#batteryCaption {
        color: #A7ADB9;
    }

    QFrame#sectionDivider {
        border: none;
        background-color: #30343D;
    }

    QLabel#batteryLabel {
        color: #E7CD77;
        font-size: 64px;
        font-weight: 700;
    }

    QLabel#metricValue {
        color: #F5F6F8;
        font-size: 28px;
        font-weight: 600;
    }

    QLabel#temperatureValue, QLabel#outputCaption {
        color: #F2F3F6;
        font-size: 14px;
        font-weight: 600;
    }

    QFrame#outputCard {
        border: 1px solid #323640;
        border-radius: 12px;
        background-color: #1B1E25;
    }

    QLabel#outputValue[active="true"] {
        color: #E7CD77;
    }

    QLabel#loadingTitle {
        color: #E2C56F;
        font-size: 28px;
        font-weight: 700;
    }

    QLabel#loadingLabel {
        color: #969DA7;
        font-size: 13px;
    }

    QProgressBar {
        min-height: 10px;
        max-height: 10px;
        border: none;
        border-radius: 5px;
        background-color: #2A2E35;
    }

    QProgressBar::chunk {
        border-radius: 5px;
        background-color: #D0B35F;
    }

    QProgressBar#batteryBar {
        min-height: 9px;
        max-height: 9px;
        border-radius: 4px;
    }

    QProgressBar#batteryBar::chunk {
        border-radius: 4px;
    }
"""
