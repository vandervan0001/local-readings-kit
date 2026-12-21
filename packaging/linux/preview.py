"""Render both launcher languages on an isolated GitHub Actions Xvfb display."""

import os
from pathlib import Path
import subprocess
import sys
from tkinter import Tk
from types import SimpleNamespace

if os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted":
    raise SystemExit("Run this check in the disposable Linux job.")

sys.path.insert(0, "/usr/share/local-readings-kit")
from readings_kit.desktop import window

for lang in ("fr", "en"):
    root = Tk()
    try:
        window(root, SimpleNamespace(url="http://127.0.0.1:8765/", folder=Path.cwd()), lang)
        root.update()
        if not root.winfo_viewable() or root.winfo_width() < 250:
            raise RuntimeError("Launcher did not render")
        subprocess.run(["import", "-window", str(root.winfo_id()), f"desktop-{lang}.png"],
                       check=True, timeout=15)
    finally:
        root.destroy()
