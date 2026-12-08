import os
import subprocess
import sys
from pathlib import Path


def set_autostart(enabled: bool) -> None:
    if sys.platform != "win32":
        raise OSError("Autostart is available on Windows.")
    import winreg

    with winreg.OpenKey(
        winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE
    ) as key:
        if enabled:
            exe = Path(sys.executable)
            if getattr(sys, "frozen", False):
                command = [str(exe)]
            else:
                windowed = exe.with_name("pythonw.exe")
                command = [str(windowed if windowed.exists() else exe), str(Path(__file__).resolve().parents[1] / "main.py")]
            winreg.SetValueEx(key, "WattWatch", 0, winreg.REG_SZ, subprocess.list2cmdline([*command, "--autostart"]))
        else:
            try:
                winreg.DeleteValue(key, "WattWatch")
            except FileNotFoundError:
                pass


def power_action(action: str) -> None:
    if sys.platform != "win32":
        raise OSError("Computer power actions require Windows.")
    flags = {"hibernate": ["/h"], "shutdown": ["/s", "/t", "0"]}[action]
    tool = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "shutdown.exe"
    subprocess.Popen([str(tool), *flags], creationflags=subprocess.CREATE_NO_WINDOW)
