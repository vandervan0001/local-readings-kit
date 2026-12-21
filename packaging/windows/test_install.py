"""Exercise the release installer on a clean, disposable Windows GitHub runner."""

from contextlib import closing
import ctypes
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import time

from build import INSTALLER, NAME, compiler


SILENT = ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"]


def folder(csidl):
    path = ctypes.create_unicode_buffer(260)
    # Resolve the current user's redirected shell folders even before first use.
    if ctypes.windll.shell32.SHGetFolderPathW(None, csidl | 0x4000, None, 0, path):
        raise RuntimeError("Could not locate the Windows shell folder.")
    return Path(path.value)


def check_stopped():
    subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                    "if (Get-Process -Name 'Local Readings Kit' -ErrorAction SilentlyContinue) { exit 1 }; exit 0"],
                   check=True, timeout=20)


def main():
    if sys.platform != "win32" or os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted":
        raise RuntimeError("Run the installation test only on a disposable GitHub Windows runner.")
    base = Path(os.environ["LOCALAPPDATA"])
    app = base / "Programs" / NAME
    exe = app / f"{NAME}.exe"
    data = base / NAME / "installation.sqlite3"
    shortcuts = [folder(n) / f"{NAME}.lnk" for n in (0x10, 0x02)]  # Desktop and Start menu
    if any(p.exists() for p in (app, data, *shortcuts)):
        raise FileExistsError("An installation or database already exists. Use a fresh runner.")
    if not INSTALLER.is_file():
        raise FileNotFoundError(INSTALLER)
    check_stopped()
    with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"], prefix="kit test ") as tmp:
        report = Path(tmp) / "self test.json"
        subprocess.run([INSTALLER, *SILENT, "/SP-", "/LANG=french"], check=True, timeout=180)
        uninstall = app / "unins000.exe"
        try:
            for item in (exe, uninstall, *shortcuts):
                if not item.is_file() or not item.stat().st_size:
                    raise RuntimeError(f"Missing installed file: {item}")
            if (app / "Inno-Setup-License.txt").read_bytes() != compiler().with_name("license.txt").read_bytes():
                raise RuntimeError("The installed Inno Setup license differs from the compiler's license.")
            check_stopped()
            subprocess.run([exe, "--self-test", report], check=True, timeout=90, cwd=tmp)
            if json.loads(report.read_text(encoding="utf-8-sig")).get("ok") is not True:
                raise RuntimeError("The installed application failed its self-test.")
            check_stopped()
            data.parent.mkdir(exist_ok=True)
            data.touch(exist_ok=False)
            with closing(sqlite3.connect(data)) as db, db:
                db.execute("CREATE TABLE marker (value TEXT)")
                db.execute("INSERT INTO marker VALUES ('keep my readings')")
            original = data.read_bytes()
        finally:
            if uninstall.is_file():
                subprocess.run([uninstall, *SILENT], check=True, timeout=120)
        deadline = time.monotonic() + 20
        while any(p.exists() for p in (exe, uninstall, *shortcuts)):
            if time.monotonic() >= deadline:
                raise RuntimeError("The uninstaller left an executable or shortcut behind.")
            time.sleep(0.2)
        check_stopped()
        if data.read_bytes() != original:
            raise RuntimeError("Uninstall changed the user's database.")
        print("Windows installation, shortcuts, self-test, shutdown and data retention verified.")


if __name__ == "__main__":
    main()
