import argparse
import os
import sqlite3
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from dotenv import load_dotenv
from PySide6.QtCore import QLockFile, QSettings, QStandardPaths, QTimer
from PySide6.QtWidgets import QApplication, QMessageBox

from app_info import APP_NAME, DEVELOPER
from core.device_setup import CredentialVault, Device
from history.store import HistoryStore
from ui.runtime import Runtime


def configured_device(vault) -> Device | None:
    host = os.environ.get("OUKITEL_HOST", "").strip()
    key = os.environ.get("OUKITEL_AUTHKEY", "").strip()
    if host and key:
        device = Device(host, key)
        device.validate()
        return device
    try:
        saved = vault.load()
    except (OSError, ValueError):
        saved = None
    if saved:
        return saved
    load_dotenv(Path(__file__).resolve().with_name(".env"))
    host = os.environ.get("OUKITEL_HOST", "").strip()
    key = os.environ.get("OUKITEL_AUTHKEY", "").strip()
    if host and key:
        device = Device(host, key)
        device.validate()
        return device
    return None


def main() -> int:
    parser = argparse.ArgumentParser(prog=APP_NAME)
    parser.add_argument("--autostart", action="store_true")
    parser.add_argument("--dry-run", action="store_true", help="Never execute Windows power actions.")
    parser.add_argument("--smoke-test", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    app = QApplication([sys.argv[0]])
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(DEVELOPER)
    app.setQuitOnLastWindowClosed(False)
    if args.smoke_test:
        with TemporaryDirectory(prefix="wattwatch-smoke-") as directory:
            return run_application(app, args, Path(directory))

    location = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation)
    if not location:
        QMessageBox.critical(None, APP_NAME, "Windows did not provide a local application data directory.")
        return 2
    return run_application(app, args, Path(location))


def run_application(app, args, data_dir: Path) -> int:
    try:
        data_dir.mkdir(parents=True, exist_ok=True)
    except OSError:
        QMessageBox.critical(None, APP_NAME, "Could not open the local application data directory.")
        return 2
    lock = QLockFile(str(data_dir / "monitor.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        QMessageBox.information(None, APP_NAME, "WattWatch is already running or its local lock is unavailable.")
        return 1

    try:
        if args.smoke_test:
            from ui.smoke_test import smoke_test
            return smoke_test(app, args.smoke_test)
        return start_desktop(app, args, data_dir)
    finally:
        lock.unlock()


def start_desktop(app, args, data_dir: Path) -> int:
    try:
        history = HistoryStore(data_dir / "telemetry.sqlite3")
    except (OSError, sqlite3.Error):
        history = None
    vault = CredentialVault()
    try:
        device = configured_device(vault)
    except (OSError, ValueError):
        device = None
    settings = QSettings(DEVELOPER, APP_NAME)
    runtime = Runtime(app, settings, history, dry_run=args.dry_run, vault=vault)
    if history is None:
        runtime.window.show_notice("Could not open local telemetry history.")
    runtime.update_storage_size()
    QTimer.singleShot(0, lambda: runtime.start(device))
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
