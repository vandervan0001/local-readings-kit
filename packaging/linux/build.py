"""Build on Debian or Ubuntu without root, pip or an installation script.

From the repository root, run /usr/bin/python3 packaging/linux/build.py --output-dir dist
to produce dist/local-readings-kit_<version>_all.deb. Requires dpkg-deb.
"""

import argparse
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
NAME = "local-readings-kit"
HOMEPAGE = f"https://github.com/vandervan0001/{NAME}"
APPLICATION = (
    "__init__.py", "__main__.py", "desktop.py", "demo.toml", "modbus.py",
    "setup.py", "shelly.py", "sources.py", "store.py", "web.py",
    "static/app.js", "static/icon.png", "static/index.html", "static/setup.css",
    "static/setup.html", "static/setup.js", "static/style.css",
)


def source(relative):
    path = ROOT / relative
    if path.resolve(strict=True) != path or not path.is_file():
        raise ValueError(f"Expected a regular project file at {relative}")
    return path


def version():
    text = source("readings_kit/__init__.py").read_text(encoding="utf-8")
    matches = re.findall(r'^__version__ = "(\d+\.\d+\.\d+)"$', text, flags=re.MULTILINE)
    if len(matches) != 1:
        raise ValueError("Expected one numeric application version")
    return matches[0]


def manifest():
    # Explicit paths exclude databases, local settings, build products and caches.
    files = {f"usr/share/{NAME}/readings_kit/{item}": f"readings_kit/{item}" for item in APPLICATION}
    icon = "readings_kit/static/icon.png"
    header = source(icon).read_bytes()[:24]
    if len(header) != 24 or header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR":
        raise ValueError("Invalid PNG application icon")
    width, height = struct.unpack(">II", header[16:24])
    if width != height or not 16 <= width <= 1024:
        raise ValueError("Expected a square application icon")
    files.update({
        f"usr/bin/{NAME}": f"packaging/linux/{NAME}",
        f"usr/share/applications/{NAME}.desktop": f"packaging/linux/{NAME}.desktop",
        f"usr/share/icons/hicolor/{width}x{height}/apps/{NAME}.png": icon,
        f"usr/share/doc/{NAME}/copyright": "LICENSE",
    })
    return files


def stage(directory):
    files = manifest()
    for destination, relative in files.items():
        target = directory / destination
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source(relative), target)
        target.chmod(0o755 if destination == f"usr/bin/{NAME}" else 0o644)

    installed_size = sum(max(1, (p.stat().st_size + 1023) // 1024) if p.is_file() else 1
                         for p in directory.rglob("*"))
    control = directory / "DEBIAN/control"
    control.parent.mkdir()
    control.write_text(f"""Package: {NAME}
Version: {version()}
Section: utils
Priority: optional
Architecture: all
Maintainer: Local Readings Kit contributors <vandervan0001@users.noreply.github.com>
Installed-Size: {installed_size}
Depends: python3 (>= 3.11), python3-tk, xdg-utils
Homepage: {HOMEPAGE}
Bugs: {HOMEPAGE}/issues
Description: desktop launcher and local dashboard for sensor readings
 Configure devices in a browser and store readings locally in SQLite.
 The simulator lets you try the dashboard without connecting hardware.
""", encoding="utf-8")
    control.chmod(0o644)
    # A build under a private umask must still be readable by desktop users.
    for folder in [directory, *directory.rglob("*")]:
        if folder.is_dir():
            folder.chmod(0o755)


def build(output):
    output.mkdir(parents=True, exist_ok=True)
    package = output / f"{NAME}_{version()}_all.deb"
    with TemporaryDirectory(dir=output) as work:
        tree = Path(work) / "root"
        stage(tree)
        temporary = Path(work) / package.name
        subprocess.run(["dpkg-deb", "--root-owner-group", "-Zxz", "--build", tree, temporary],
                       check=True, timeout=60)
        temporary.chmod(0o644)
        os.replace(temporary, package)
    return package


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build the Debian/Ubuntu desktop package")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "dist")
    print(build(parser.parse_args().output_dir.resolve()))
