import json
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtCore import QSettings
from PySide6.QtGui import QIcon

from history.store import HistoryStore
from ui.overview import ICON_DIR
from ui.runtime import Runtime
from ui.setup_wizard import SetupWizard


def smoke_test(app, marker: Path) -> int:
    try:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            settings = QSettings(str(root / "test.ini"), QSettings.Format.IniFormat)
            runtime = Runtime(app, settings, HistoryStore(root / "history.sqlite3"), dry_run=True)
            runtime.window.show()
            runtime.desktop.set_overlay_visible(True)
            runtime.window.tabs.button(1).click()
            runtime.window.tabs.button(2).click()
            runtime.window.settings_page.theme.setCurrentIndex(1)
            wizard = SetupWizard(runtime.vault, runtime.window.theme, parent=runtime.window)
            wizard.show()
            app.processEvents()
            if (
                wizard.currentId() != 0
                or QIcon(str(ICON_DIR / "wattwatch.svg")).pixmap(48, 48).isNull()
                or runtime.window.settings_page.appearance != "light"
                or runtime.window.grab().isNull()
                or runtime.desktop.overlay.grab().isNull()
            ):
                raise RuntimeError("The desktop UI or its bundle resources failed to render.")
            wizard.close()
            runtime.stop()
            runtime.window.close()
        marker.write_text(json.dumps({"status": "ok", "surfaces": ["window", "overlay", "wizard"]}), encoding="utf-8")
        return 0
    except Exception as exc:
        marker.write_text(json.dumps({"status": "error", "type": type(exc).__name__, "message": str(exc)}), encoding="utf-8")
        return 2
