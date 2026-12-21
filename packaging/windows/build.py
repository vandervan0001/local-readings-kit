"""Build the per-user installer from the existing Windows x64 PyInstaller directory."""

from hashlib import sha256
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[2]
NAME = "Local Readings Kit"
VERSION = runpy.run_path(str(ROOT / "readings_kit" / "__init__.py"))["__version__"]
INSTALLER = ROOT / "dist" / f"Local-Readings-Kit-{VERSION}-windows-x64-setup.exe"

# https://github.com/jrsoftware/issrc/blob/is-6_7_1/license.txt
# The reviewed permission and conditions cover commercial distribution. Preserve
# the compiler's notices and URLs and include its own unmodified license.
LICENSE_SHA256 = "5cd8a03aaeba0ce12986a01d8d216b0e436c71edd0b9061c655d93b8a70386f7"


def compiler():
    for variable in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        if variable not in os.environ:
            continue
        base = Path(os.environ[variable])
        if variable == "LOCALAPPDATA":
            base /= "Programs"
        candidate = base / "Inno Setup 6" / "ISCC.exe"
        if candidate.is_file():
            return candidate
    found = shutil.which("ISCC.exe")
    if not found:
        raise RuntimeError("Install Inno Setup 6 before building the Windows installer.")
    return Path(found)


def main():
    if sys.platform != "win32":
        raise RuntimeError("Build the Windows installer on Windows x64.")
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", VERSION):
        raise ValueError("Expected a three-part release version.")
    if not (ROOT / "dist" / NAME / f"{NAME}.exe").is_file():
        raise FileNotFoundError("Build the PyInstaller directory first.")
    if INSTALLER.exists():
        raise FileExistsError(f"Use a clean output directory. Found {INSTALLER}")
    iscc = compiler()
    license_text = iscc.with_name("license.txt").read_text(encoding="utf-8-sig")
    digest = sha256(" ".join(license_text.split()).encode()).hexdigest()
    if digest != LICENSE_SHA256:
        raise RuntimeError(f"Review the installed Inno Setup license before distribution ({digest}).")
    print(f"Inno Setup license verified ({digest}).", flush=True)
    subprocess.run([iscc, Path(__file__).with_name("installer.iss").resolve()], check=True,
                   cwd=ROOT, env=dict(os.environ, LRK_VERSION=VERSION, LRK_ROOT=str(ROOT)), timeout=300)
    if not INSTALLER.is_file() or not INSTALLER.stat().st_size:
        raise RuntimeError("No Windows installer produced.")
    print(INSTALLER)


if __name__ == "__main__":
    main()
