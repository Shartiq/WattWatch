import io
import os
import shutil
import struct
import subprocess
import sys
from importlib import metadata
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QGuiApplication, QIcon


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app_info import VERSION


def make_ico(destination: Path) -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QGuiApplication([])
    icon = QIcon(str(ROOT / "ui/icons/wattwatch.svg"))
    sizes = (16, 24, 32, 48, 64, 128, 256)
    images = []
    for size in sizes:
        target = QBuffer()
        target.open(QIODevice.OpenModeFlag.WriteOnly)
        if not icon.pixmap(size, size).save(target, "PNG"):
            raise RuntimeError("Could not render the application icon.")
        images.append(bytes(target.data()))
    output = io.BytesIO()
    output.write(struct.pack("<HHH", 0, 1, len(sizes)))
    offset = 6 + 16 * len(sizes)
    for size, data in zip(sizes, images):
        output.write(struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset))
        offset += len(data)
    for data in images:
        output.write(data)
    destination.write_bytes(output.getvalue())
    app.quit()


def add_notices(bundle: Path) -> None:
    for name in ("LICENSE", "THIRD_PARTY_NOTICES.md"):
        shutil.copy2(ROOT / name, bundle / name)
    shutil.copy2(ROOT / "docs/portable.md", bundle / "README.md")
    notices = bundle / "licenses"
    notices.mkdir(exist_ok=True)
    for label in ("LGPL-3.0-only", "GPL-3.0-only"):
        shutil.copy2(ROOT / "licenses" / f"{label}.txt", notices / f"{label}.txt")
    python_license = Path(sys.base_prefix) / "LICENSE.txt"
    if python_license.is_file():
        shutil.copy2(python_license, notices / "Python-LICENSE.txt")
    for package in ("cryptography", "python-dotenv", "cffi", "pycparser", "PyInstaller"):
        dist = metadata.distribution(package)
        for file in dist.files or ():
            if ".dist-info" in file.as_posix() and "license" in file.name.lower():
                source = Path(dist.locate_file(file))
                if source.is_file():
                    shutil.copy2(source, notices / f"{package}-{file.name}")


def main() -> None:
    if sys.platform != "win32":
        raise SystemExit("Build the Windows portable distribution on Windows.")
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    icon = build / "wattwatch.ico"
    make_ico(icon)
    dist = ROOT / "dist"
    subprocess.run([
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--onedir", "--windowed",
        "--name", "WattWatch", "--icon", str(icon),
        "--add-data", f"{(ROOT / 'ui/icons').as_posix()}:ui/icons",
        "--hidden-import", "PySide6.QtSvg",
        "--specpath", str(build), "--workpath", str(build / "pyinstaller"),
        "--distpath", str(dist), str(ROOT / "main.py"),
    ], cwd=ROOT, check=True)
    bundle = dist / "WattWatch"
    add_notices(bundle)
    target = shutil.make_archive(str(dist / f"WattWatch-{VERSION}-windows-x64"), "zip", dist, "WattWatch")
    print(target)


if __name__ == "__main__":
    main()
