"""Inspect and run the built package without installing it or changing the host.

Ubuntu CI prerequisites: dpkg, desktop-file-utils, python3-tk, xdg-utils, xvfb, xauth.
Run xvfb-run -a /usr/bin/python3 packaging/linux/test_package.py dist/local-readings-kit_*_all.deb
as an ordinary user, from the repository root.
"""

import argparse
from configparser import ConfigParser
from email.parser import Parser
import io
import json
import os
from pathlib import Path
import subprocess
import tarfile
from tempfile import TemporaryDirectory

from build import NAME, manifest, source, version


def check(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def archive(package, flag, expected):
    stream = subprocess.check_output(["dpkg-deb", flag, package], timeout=30)
    found = set()
    with tarfile.open(fileobj=io.BytesIO(stream)) as tar:
        for member in tar:
            name = member.name.removeprefix("./")
            check(member.uid == member.gid == 0, f"Unexpected owner for {name}")
            if member.isdir():
                check(member.mode == 0o755, f"Unexpected directory permissions on {name}")
                check(name in ("", ".") or any(p.startswith(name + "/") for p in expected),
                      f"Unexpected directory {name}")
                continue
            check(member.isfile() and name in expected and name not in found, f"Unexpected entry {name}")
            check(member.mode == (0o755 if name == f"usr/bin/{NAME}" else 0o644),
                  f"Unexpected file permissions on {name}")
            found.add(name)
    check(found == set(expected), f"Missing files: {set(expected) - found}")


def inspect(package, root):
    check(package.name == f"{NAME}_{version()}_all.deb", "Unexpected package name or version")
    files = manifest()
    # Control must contain metadata only. There are no root installation hooks.
    archive(package, "--ctrl-tarfile", {"control"})
    archive(package, "--fsys-tarfile", files)
    control = subprocess.check_output(["dpkg-deb", "--field", package], text=True, timeout=15)
    fields = Parser().parsestr(control)
    for key, value in (("Package", NAME), ("Version", version()), ("Architecture", "all"),
                       ("Depends", "python3 (>= 3.11), python3-tk, xdg-utils")):
        check(fields[key] == value, f"Unexpected {key}")
    subprocess.run(["dpkg-deb", "--extract", package, root], check=True, timeout=30)
    for target, relative in files.items():
        check((root / target).read_bytes() == source(relative).read_bytes(), f"Content mismatch for {target}")
    entry = root / f"usr/share/applications/{NAME}.desktop"
    subprocess.run(["desktop-file-validate", entry], check=True, timeout=15)
    parser = ConfigParser(interpolation=None)
    parser.read(entry, encoding="utf-8")
    settings = parser["Desktop Entry"]
    check(settings["Terminal"] == "false" and settings["Icon"] == NAME, "Desktop integration missing")
    check(settings["Exec"] == f"/usr/bin/{NAME}", "Wrong desktop command")
    launcher = root / settings["Exec"].lstrip("/")
    check(launcher.read_bytes().splitlines()[0] == b"#!/usr/bin/python3 -I", "Expected isolated Python")
    print(f"Verified {len(files)} files, dependency metadata and desktop entry.", flush=True)
    return launcher


def run(package):
    check(os.geteuid() != 0, "Run the desktop check as an ordinary user.")
    with TemporaryDirectory(prefix="readings-deb-") as temp:
        base = Path(temp)
        launcher = inspect(package, base / "extracted")
        env = os.environ.copy()
        for variable in ("XDG_DATA_HOME", "XDG_STATE_HOME", "XDG_CONFIG_HOME", "XDG_CACHE_HOME",
                         "XDG_RUNTIME_DIR", "TMPDIR"):
            folder = base / variable
            folder.mkdir(mode=0o700)
            env[variable] = str(folder)
        # Launch outside the checkout and ensure Python never imports from the caller's path.
        env["PYTHONPATH"] = str(base)
        (base / "sitecustomize.py").write_text("raise SystemExit('Python isolation missing')\n")
        report = base / "desktop.json"
        subprocess.run([launcher, "--self-test", report], env=env, cwd=base, check=True, timeout=45)
        result = json.loads(report.read_text(encoding="utf-8"))
        check(result.get("ok") is True, "Packaged desktop self-test failed")
        print("Packaged desktop self-test passed.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description="Check the Debian/Ubuntu desktop package in isolation")
    cli.add_argument("package", type=Path)
    run(cli.parse_args().package.resolve(strict=True))
