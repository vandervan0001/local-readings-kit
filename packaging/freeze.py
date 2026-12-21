"""Build a self-contained GUI with the active Python runtime and Tk."""

import argparse
from hashlib import sha256
from importlib.metadata import distribution
from pathlib import Path
import runpy
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
NAME = "Local Readings Kit"
VERSION = runpy.run_path(str(ROOT / "readings_kit" / "__init__.py"))["__version__"]


def windows_notices(work):
    # CPython's Windows distribution can omit the separate Tcl/Tk notices.
    from tkinter import Tcl
    from urllib.request import urlopen
    version = Tcl().eval("info patchlevel")
    if version != "8.6.15":
        raise RuntimeError(f"Review the notices for Tcl/Tk {version} before distribution.")
    for library, digest in (
        ("tcl", "c0a69a2bfd757361ec7e6143973b103c90409316b49e9c88db26ad6388e79f16"),
        ("tk", "2cde822b93ca16ae535c954b7dfe658b4ad10df2a193628d1b358f1765e8b198"),
    ):
        url = f"https://raw.githubusercontent.com/tcltk/{library}/core-8-6-15/license.terms"
        with urlopen(url, timeout=20) as stream:
            data = stream.read()
        if sha256(data).hexdigest() != digest:
            raise RuntimeError(f"Unexpected {library} notice")
        notice = work / library / "license.terms"
        notice.parent.mkdir(exist_ok=True)
        notice.write_bytes(data)
        yield notice


def notices(work):
    yield ROOT / "LICENSE"
    installer = distribution("pyinstaller")
    yield next(installer.locate_file(item) for item in installer.files if item.name == "COPYING.txt")
    runtime = Path(sys.base_prefix)
    if sys.platform == "win32":
        yield runtime / "LICENSE.txt"
        yield from windows_notices(work)
    else:
        # The full python-build-standalone archive ships its notices next to install/.
        licenses = runtime.parent / "licenses"
        if not all((licenses / f"LICENSE.{name}.txt").exists() for name in ("cpython", "tcl", "sqlite")):
            raise RuntimeError("Build with Python from the full standalone distribution.")
        yield from sorted(licenses.glob("LICENSE.*.txt"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "dist")
    parser.add_argument("--work", type=Path, default=ROOT / "build")
    parser.add_argument("--identity", help="Developer ID Application signing identity on macOS")
    args = parser.parse_args()
    if sys.platform not in ("win32", "darwin"):
        parser.error("Use the Debian build on Linux")
    work = args.work.resolve()
    work.mkdir(exist_ok=True, parents=True)
    command = [sys.executable, "-m", "PyInstaller.utils.cliutils.makespec",
               "--onedir", "--windowed", "--noupx", "--name", NAME,
               "--paths", str(ROOT), "--specpath", str(work)]
    if sys.platform == "darwin":
        command.extend(["--icon", str(ROOT / "packaging/app.icns"),
                        "--osx-bundle-identifier", "io.github.vandervan0001.local-readings-kit"])
        if args.identity:
            command.extend(["--codesign-identity", args.identity])
    else:
        command.extend(["--icon", str(ROOT / "packaging/app.ico")])
    for name in ("icon.png", "index.html", "setup.html", "app.js", "setup.js", "setup.css", "style.css"):
        path = ROOT / "readings_kit/static" / name
        command.extend(["--add-data", f"{path}:readings_kit/static"])
    for path in notices(work):
        subdir = path.parent.name if path.name == "license.terms" else ""
        command.extend(["--add-data", f"{path}:notices/{subdir}"])
    command.append(str(ROOT / "packaging/launch.py"))
    subprocess.run(command, check=True, cwd=ROOT, timeout=600)
    spec = work / f"{NAME}.spec"
    if sys.platform == "darwin":
        template = spec.read_text(encoding="utf-8")
        anchor = "app = BUNDLE(\n    coll,\n"
        if template.count(anchor) != 1:
            raise RuntimeError("Review the macOS bundle template before building.")
        info = {"CFBundleVersion": VERSION, "NSLocalNetworkUsageDescription":
                "Read measurements from a device you configure on your private network."}
        spec.write_text(template.replace(anchor, anchor + f"    version={VERSION!r}, info_plist={info!r},\n"),
                        encoding="utf-8")
    subprocess.run([sys.executable, "-m", "PyInstaller", "--distpath", str(args.output.resolve()),
                    "--workpath", str(work / "work"), str(spec)], check=True, cwd=ROOT, timeout=600)


if __name__ == "__main__":
    main()
