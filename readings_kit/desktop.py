"""Desktop entry point. No terminal, login item, admin rights or system service."""

from contextlib import ExitStack, closing
from datetime import datetime
import http.client
import json
import locale
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event, Thread
import time
from tkinter import Tk, Label, Button, Frame, PhotoImage, filedialog, messagebox

from . import __version__
from .setup import Setup
from .store import copy_database
from .web import Health, make_server

NAME = "Local Readings Kit"
ICON = Path(__file__).with_name("static") / "icon.png"
NAVY = "#183a46"
TEAL = "#087068"
LIGHT = "#f3f6f6"


def data_folder():
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / NAME
    if sys.platform == "win32":
        return Path(os.environ["LOCALAPPDATA"]) / NAME
    default = Path.home() / ".local" / "share"
    parent = Path(os.environ.get("XDG_DATA_HOME", ""))
    return (parent if parent.is_absolute() else default) / "local-readings-kit"


def language():
    try:
        if sys.platform == "darwin":
            lang = subprocess.check_output(["/usr/bin/defaults", "read", "-g", "AppleLocale"],
                                           text=True, timeout=3).strip()
        else:
            lang = locale.getlocale()[0] or ""
        return "fr" if lang.lower().startswith(("fr", "french")) else "en"
    except (ValueError, OSError, subprocess.SubprocessError):
        return "en"


def launch(target):
    if sys.platform == "win32":
        os.startfile(str(target))
    else:
        opener = "/usr/bin/open" if sys.platform == "darwin" else "/usr/bin/xdg-open"
        subprocess.Popen([opener, str(target)], stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def install_mac(root, text):
    if sys.platform != "darwin" or not getattr(sys, "frozen", False):
        return False
    bundle = Path(sys.executable).resolve().parents[2]
    destination = Path.home() / "Applications"
    if bundle.suffix != ".app" or bundle.parent in (Path("/Applications"), destination):
        return False
    target = destination / f"{NAME}.app"
    if target.exists():
        messagebox.showinfo(NAME, text(
            "Une copie est déjà installée. Pour la mettre à jour, quittez-la et remplacez-la dans Applications. Vos relevés restent dans un dossier séparé.",
            "A copy is already installed. To update it, quit and replace it in Applications. Your readings are stored separately."), parent=root)
        return True
    if not messagebox.askokcancel(NAME, text(
            "Installer Local Readings Kit dans votre dossier Applications puis ouvrir le tableau de bord ? Python est inclus.",
            "Install Local Readings Kit in your Applications folder and open the dashboard? Python is included."), parent=root):
        return True
    destination.mkdir(mode=0o700, exist_ok=True)
    with TemporaryDirectory(dir=destination) as tmp:
        copy = Path(tmp) / target.name
        subprocess.run(["/usr/bin/ditto", bundle, copy], check=True, timeout=90)
        subprocess.run(["/usr/bin/codesign", "--verify", "--deep", "--strict", copy],
                       check=True, timeout=40)
        if target.exists():
            raise FileExistsError(target)
        copy.rename(target)
    subprocess.run(["/usr/bin/open", "-n", target], check=True, timeout=10)
    return True


class Session:
    """One collector and one loopback HTTP server per data directory."""

    def __init__(self, folder, stack):
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.folder = folder
        # The OS releases this database lock on exit, even after a crash.
        lock = stack.enter_context(closing(sqlite3.connect(folder / "desktop.lock", timeout=0)))
        try:
            lock.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError as exc:
            if exc.sqlite_errorcode == sqlite3.SQLITE_BUSY:
                raise BlockingIOError(NAME) from exc
            raise
        self.setup = Setup(folder / "installation.sqlite3")
        self.health = Health()
        self.stop = Event()
        self.server = make_server(self.setup.store, self.setup.config, self.health, 0, self.setup)
        self.url = f"http://127.0.0.1:{self.server.server_port}/"
        stack.callback(self.server.server_close)
        server = Thread(target=self.server.serve_forever, args=(0.1,), daemon=True)
        server.start()
        stack.callback(server.join)
        stack.callback(self.server.shutdown)
        worker = Thread(target=self.collect, daemon=True)
        worker.start()
        stack.callback(worker.join, 10)
        stack.callback(self.stop.set)

    def collect(self):
        while not self.stop.is_set():
            try:
                self.setup.cycle(self.health, self.stop)
            except (OSError, sqlite3.Error, ValueError):
                self.health.update(int(time.time()), ["Storage error"])
            self.stop.wait(self.setup.config["interval_seconds"])


def window(root, session, lang):
    def text(fr, en):
        return fr if lang == "fr" else en

    def browse():
        launch(session.url + "?lang=" + lang)

    def backup():
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        target = filedialog.asksaveasfilename(parent=root, defaultextension=".sqlite3",
                                             initialfile=f"readings-{stamp}.sqlite3")
        if not target:
            return
        try:
            copy_database(session.setup.store.path, target)
        except (OSError, sqlite3.Error, ValueError):
            messagebox.showerror(NAME, text(
                "Échec de la sauvegarde. Utilisez un nom libre et un dossier accessible.",
                "Backup failed. Choose an unused name in a writable folder."), parent=root)
        else:
            messagebox.showinfo(NAME, text("Sauvegarde terminée.", "Backup complete."), parent=root)

    def switch():
        nonlocal lang
        lang = "en" if lang == "fr" else "fr"
        translate()

    def translate():
        switcher.config(text=text("English", "Français"))
        info.config(text=text("Tableau de bord local", "Local dashboard"))
        hint.config(text=text("Gardez cette fenêtre ouverte pendant la collecte.",
                              "Keep this window open to collect readings."))
        open_button.config(text=text("Ouvrir le tableau de bord", "Open dashboard"))
        save.config(text=text("Sauvegarder", "Back up"))
        files.config(text=text("Dossier des données", "Data folder"))
        quit_button.config(text=text("Quitter", "Quit"))

    root.configure(background=LIGHT)
    root.resizable(False, False)
    head = Frame(root, bg=NAVY)
    head.pack(fill="x")
    logo = PhotoImage(file=str(ICON)).subsample(5)
    root.logo = logo
    if sys.platform != "darwin":
        root.iconphoto(True, logo)
    Label(head, image=logo, bg=NAVY).pack(side="left", padx=(15, 4), pady=12)
    Label(head, text=NAME, font=("TkDefaultFont", 15, "bold"), fg="white", bg=NAVY).pack(side="left")
    switcher = Button(head, command=switch, highlightthickness=0)
    switcher.pack(side="right", padx=16)
    body = Frame(root, bg=LIGHT, padx=24, pady=20)
    body.pack(fill="both")
    info = Label(body, fg=TEAL, bg=LIGHT, font=("TkDefaultFont", 14, "bold"))
    info.pack(anchor="w")
    Label(body, text=session.url, fg=NAVY, bg=LIGHT).pack(anchor="w", pady=(3, 12))
    open_button = Button(body, command=browse, default="active", padx=20, pady=6)
    open_button.pack(fill="x")
    hint = Label(body, bg=LIGHT, fg="#3c5763", wraplength=370, justify="left")
    hint.pack(anchor="w", pady=(12, 14))
    bar = Frame(body, bg=LIGHT)
    bar.pack(fill="x")
    save = Button(bar, command=backup)
    save.pack(side="left")
    files = Button(bar, command=lambda: launch(session.folder))
    files.pack(side="left", padx=6)
    quit_button = Button(bar, command=root.quit)
    quit_button.pack(side="right")
    root.protocol("WM_DELETE_WINDOW", root.quit)
    if sys.platform == "darwin":
        root.createcommand("tk::mac::Quit", root.quit)
    root.bind("<Return>", lambda event: browse())
    translate()
    return browse


def self_test(root, session):
    root.update()
    if not root.winfo_viewable() or root.winfo_width() < 250:
        raise RuntimeError("Desktop window did not open")
    if not ICON.is_file():
        raise RuntimeError("Missing icon")
    with closing(http.client.HTTPConnection("127.0.0.1", session.server.server_port, timeout=5)) as client:
        for path, marker in [("/", b"/setup.js"), ("/setup.js", b"Simulator"), ("/setup.css", b".wizard")]:
            client.request("GET", path)
            response = client.getresponse()
            if response.status != 200 or marker not in response.read():
                raise RuntimeError("Missing startup resource " + path)
    preview = session.setup.test(session.setup.version, {
        "action": "new", "source": "simulated", "name": "Test", "metric": "Temperature",
        "low": 18, "high": 24, "unit": "°C",
    })
    session.setup.save(session.setup.version, preview["ticket"], session.health)
    backup = session.folder / "snapshot.sqlite3"
    copy_database(session.setup.store.path, backup)
    if Setup(backup).store.latest()[0]["value"] != preview["value"]:
        raise RuntimeError("Backup mismatch")
    return {"ok": True, "version": __version__, "python": sys.version.split()[0],
            "tk": str(root.tk.call("info", "patchlevel")), "sqlite": sqlite3.sqlite_version,
            "window": root.winfo_geometry()}


def main():
    testing = len(sys.argv) == 3 and sys.argv[1] == "--self-test"
    root = Tk(className="LocalReadingsKit")
    root.withdraw()
    root.title(f"{NAME}   {__version__}")
    lang = language()

    def text(fr, en):
        return fr if lang == "fr" else en

    try:
        if not testing and install_mac(root, text):
            return 0
        with ExitStack() as stack:
            folder = Path(stack.enter_context(TemporaryDirectory())) if testing else data_folder()
            session = Session(folder, stack)
            browse = window(root, session, lang)
            root.deiconify()
            if testing:
                result = self_test(root, session)
            else:
                root.after(300, browse)
                root.mainloop()
        if testing:
            with Path(sys.argv[2]).open("x", encoding="utf-8") as report:
                json.dump(result, report)
        return 0
    except Exception as exc:
        if testing:
            raise
        if isinstance(exc, BlockingIOError):
            message = text("Le kit est déjà ouvert. Revenez à sa fenêtre pour ouvrir le tableau de bord.",
                           "The kit is already running. Return to its window to open the dashboard.")
        else:
            message = text("Impossible de démarrer. Vérifiez le dossier de données.",
                           "Unable to start. Check the data folder.") + "\n" + str(exc)
        messagebox.showerror(NAME, message, parent=root)
        return 1
    finally:
        root.destroy()


if __name__ == "__main__":
    sys.exit(main())
