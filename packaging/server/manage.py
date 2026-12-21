"""Administrative backup and restore for the Linux server installation."""

import argparse
from contextlib import closing, contextmanager
from datetime import datetime, timezone
import fcntl
from http.client import HTTPConnection, HTTPException
import json
import os
from pathlib import Path
import pwd
import sqlite3
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent / "app"))

from readings_kit.store import Store, connect, copy_database
from readings_kit.web import dashboard_origin

CONFIG = Path("/etc/local-readings-kit/server.json")
LOCK = Path("/run/lock/local-readings-kit.lock")
SERVICE = "local-readings-kit.service"
ACCOUNT = "lrk-server"
DATABASE = "installation.sqlite3"
BACKEND_PORT = 8766


class AdminError(ValueError):
    def __init__(self, en, fr):
        super().__init__(en)
        self.fr = fr


@contextmanager
def admin_lock():
    fd = os.open(LOCK, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        info = os.fstat(fd)
        if info.st_uid != 0 or not stat.S_ISREG(info.st_mode) or info.st_mode & 0o022:
            raise AdminError("The administration lock has unsafe permissions.",
                             "Les permissions du verrou d’administration sont incorrectes.")
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise AdminError("Another server administration command is running.",
                             "Une autre commande d’administration du serveur est en cours.") from exc
        yield
    finally:
        os.close(fd)


def command(*args):
    return subprocess.run(args, check=True, text=True, stdout=subprocess.PIPE, timeout=60).stdout.strip()


def systemctl(*args):
    return command("/usr/bin/systemctl", *args, SERVICE)


def sqlite_sidecars(path):
    return tuple(path.with_name(path.name + suffix) for suffix in ("-wal", "-shm", "-journal"))


def database_on_mount(settings):
    folder = Path(settings["data_dir"])
    expected_mount = Path(settings["mount_point"])
    if (not folder.is_absolute() or not expected_mount.is_absolute()
            or folder == expected_mount or not folder.is_relative_to(expected_mount)
            or folder.resolve(strict=True) != folder or not folder.is_dir()):
        raise AdminError("The configured data folder is invalid.",
                         "Le dossier de données configuré est incorrect.")
    mounts = json.loads(command("/usr/bin/findmnt", "--json", "--output", "TARGET", "--target", str(folder)))
    actual_mount = Path(mounts["filesystems"][0]["target"])
    if actual_mount != expected_mount:
        raise AdminError(f"Mount {expected_mount} is unavailable for {folder}.",
                         f"Le volume monté sur {expected_mount} est indisponible pour {folder}.")
    account = pwd.getpwnam(ACCOUNT)
    database = folder / DATABASE
    for path in (folder, database, *sqlite_sidecars(database)):
        try:
            info = path.lstat()
        except FileNotFoundError:
            if path in (folder, database):
                raise
            continue
        right_type = stat.S_ISDIR if path == folder else stat.S_ISREG
        if not right_type(info.st_mode) or info.st_uid != account.pw_uid or info.st_mode & 0o022:
            raise AdminError(f"Unexpected owner, permissions or file type for {path}.",
                             f"Propriétaire, permissions ou type de fichier inattendus pour {path}.")
    return database


def absolute_path(value):
    path = Path(value)
    if not path.is_absolute():
        raise argparse.ArgumentTypeError("An absolute path is required. / Saisissez un chemin absolu.")
    return path


def flush_directory(path):
    fd = os.open(path, os.O_DIRECTORY | os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def finish_sqlite_writes(path):
    with closing(connect(path, "rw")) as db:
        if db.execute("PRAGMA journal_mode=DELETE").fetchone() != ("delete",):
            raise AdminError("Could not close the database journal.", "Impossible de fermer le journal SQLite.")
    if any(os.path.lexists(sidecar) for sidecar in sqlite_sidecars(path)):
        raise AdminError("The database journal is still present.", "Le journal SQLite est toujours présent.")


def start_server():
    systemctl("start")
    systemctl("is-active", "--quiet")


def restore(settings, database, source):
    if not source.is_file():
        raise AdminError(f"No backup file found at {source}.", f"Aucun fichier de sauvegarde à {source}.")
    if source.samefile(database):
        raise AdminError("Choose a backup other than the installed database.",
                         "Choisissez une sauvegarde distincte de la base installée.")
    account = pwd.getpwnam(ACCOUNT)
    with TemporaryDirectory(prefix=".restore-", dir=database.parent) as temporary:
        stage = Path(temporary)
        incoming = stage / "incoming.sqlite3"
        copy_database(source, incoming)
        Store.guided(incoming)
        finish_sqlite_writes(incoming)
        os.chown(incoming, account.pw_uid, account.pw_gid)
        when = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        suffix = stage.name.removeprefix(".restore-")
        previous = database.with_name(f"installation.before-restore-{when}-{suffix}.sqlite3")
        state = systemctl("show", "--property=ActiveState", "--value")
        if state not in {"active", "inactive", "failed"}:
            raise AdminError("Wait for the service to finish starting or stopping.",
                             "Attendez la fin du démarrage ou de l’arrêt du service.")

        swapping = False
        try:
            systemctl("stop")
            database_on_mount(settings)
            copy_database(database, previous)
            flush_directory(database.parent)
            finish_sqlite_writes(database)
            swapping = True
            os.replace(incoming, database)
            flush_directory(database.parent)
            if state != "inactive":
                start_server()
        except (Exception, KeyboardInterrupt) as failure:
            replaced = swapping and not incoming.exists()
            try:
                if replaced:
                    systemctl("stop")
                    database_on_mount(settings)
                    rollback = stage / "rollback.sqlite3"
                    copy_database(previous, rollback)
                    os.chown(rollback, account.pw_uid, account.pw_gid)
                    for sidecar in sqlite_sidecars(database):
                        if os.path.lexists(sidecar):
                            os.replace(sidecar, stage / sidecar.name)
                    os.replace(rollback, database)
                    flush_directory(database.parent)
                if state == "active":
                    start_server()
            except Exception as exc:
                raise AdminError(f"Restore and recovery failed. Check the service and {previous}.",
                                 f"La restauration et la reprise ont échoué. Vérifiez le service et {previous}.") from exc
            if replaced:
                raise AdminError(f"Restore failed. The previous database is back in place. {failure}",
                                 f"La restauration a échoué. La base précédente a été remise en place. {failure}") from failure
            raise
    return previous, state != "inactive"


def wait_for_backend(origin):
    host = urlsplit(dashboard_origin(origin)).netloc
    deadline = monotonic() + 12
    while (remaining := deadline - monotonic()) > 0:
        try:
            with closing(HTTPConnection("127.0.0.1", BACKEND_PORT, timeout=min(1, remaining))) as client:
                client.request("GET", "/api/setup", headers={"Host": host})
                with client.getresponse() as response:
                    if response.status == 200:
                        result = json.loads(response.read(512 * 1024))
                        if isinstance(result, dict) and isinstance(result.get("devices"), list):
                            return
        except (OSError, ValueError, HTTPException):
            pass
        sleep(max(0, min(0.3, deadline - monotonic())))
    raise AdminError("The setup wizard did not respond.", "L’assistant de configuration ne répond pas.")


def main():
    parser = argparse.ArgumentParser(prog="local-readings-server")
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("backup").add_argument("output", type=absolute_path)
    actions.add_parser("restore").add_argument("input", type=absolute_path)
    actions.add_parser("ready").add_argument("origin")
    args = parser.parse_args()
    french = False
    try:
        if args.action == "ready":
            wait_for_backend(args.origin)
            return 0
        if os.geteuid() != 0:
            raise AdminError("Run the command with sudo. / Lancez la commande avec sudo.",
                             "Lancez la commande avec sudo.")
        with admin_lock():
            settings = json.loads(CONFIG.read_text(encoding="utf-8"))
            french = settings["language"] == "fr"
            database = database_on_mount(settings)
            if args.action == "backup":
                copy_database(database, args.output)
                print(f"Sauvegarde enregistrée dans {args.output}" if french
                      else f"Backup saved to {args.output}")
            else:
                previous, running = restore(settings, database, args.input)
                print(f"Base restaurée. Sauvegarde précédente dans {previous}" if french
                      else f"Database restored. Previous backup saved to {previous}")
                if not running:
                    print("Le service reste arrêté." if french else "The service remains stopped.")
    except (OSError, ValueError, KeyError, sqlite3.Error, subprocess.SubprocessError, KeyboardInterrupt) as exc:
        prefix = "Opération échouée." if french else "Operation failed."
        detail = exc.fr if french and isinstance(exc, AdminError) else str(exc)
        print(f"{prefix} {detail}".rstrip(), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
