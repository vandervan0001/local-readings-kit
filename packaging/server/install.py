"""Interactive setup for a dedicated Debian or Ubuntu server."""

from contextlib import closing
import fcntl
import getpass
from functools import partial
from http.client import HTTPConnection
import ipaddress
import json
import os
from pathlib import Path
import pwd
import re
import shutil
import socket
import stat
import subprocess
import sys
from time import monotonic, sleep
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, build_opener

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from readings_kit.web import dashboard_origin

APP = Path("/opt/local-readings-kit-server")
CONFIG = Path("/etc/local-readings-kit")
CADDYFILE = CONFIG / "Caddyfile"
STATE = CONFIG / "server.json"
MASK = Path("/etc/systemd/system/caddy.service")
CADDY_DROPIN = Path("/etc/systemd/system/caddy.service.d/40-local-readings-kit.conf")
SERVICE = "local-readings-kit.service"
UNIT = MASK.parent / SERVICE
APT_MARK = CONFIG / "apt-caddy-pending"
MANAGER = Path("/usr/local/bin/local-readings-server")
ACCOUNT = "lrk-server"
LOCAL_ORIGIN = "http://127.0.0.1:8765"
BACKEND_PORT = 8766
DEFAULT_DATA = Path("/var/lib/local-readings-kit")
LOCAL_FILESYSTEMS = {"ext4", "xfs", "btrfs", "f2fs", "zfs", "ext3", "ext2"}
LANGUAGE = sys.argv[1] if len(sys.argv) == 2 else "fr"
LOCK = "/run/lock/local-readings-kit.lock"


def tr(fr, en):
    return en if LANGUAGE == "en" else fr


def say(fr, en):
    print(tr(fr, en), flush=True)


def fail(fr, en):
    raise ValueError(tr(fr, en))


def prompt(fr, en, default=None):
    hint = f" [{default}]" if default is not None else ""
    return input(f"{tr(fr, en)}{hint} › ").strip() or default or ""


def run(*args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def output(*args):
    return run(*args, capture_output=True, text=True).stdout.strip()


def systemctl(*args):
    run("/usr/bin/systemctl", *args)


def busy_ports(*ports):
    listeners = output("/usr/bin/ss", "-H", "-ltn").splitlines()
    return {int(address.rsplit(":", 1)[-1]) for row in listeners
            if (address := row.split()[3]) and address.rsplit(":", 1)[-1].isdigit()} & set(ports)


def collect_origin():
    say("1. Tunnel SSH. Aucun domaine nécessaire. Recommandé pour démarrer.",
        "1. SSH tunnel. No domain needed. Recommended for your first installation.")
    say("2. HTTPS. Nécessite votre domaine et les ports 80 et 443 ouverts sur le VPS.",
        "2. HTTPS. Requires your domain and ports 80 and 443 open on the VPS.")
    while True:
        choice = prompt("Mode d’accès", "Access mode", "1")
        if choice == "1":
            return LOCAL_ORIGIN
        if choice == "2":
            domain = prompt("Nom complet du domaine, par exemple releves.example.net",
                            "Full domain name, for example readings.example.net (ASCII)").lower()
            try:
                origin = dashboard_origin(f"https://{domain}")
                records = socket.getaddrinfo(domain, 443, type=socket.SOCK_STREAM)
                if records and all(ipaddress.ip_address(record[4][0]).is_global for record in records):
                    return origin
            except (ValueError, OSError):
                pass
            say("Le domaine doit déjà avoir un enregistrement DNS public. Vérifiez-le ou choisissez le tunnel SSH.",
                "The domain must already have a public DNS record. Check DNS or choose the SSH tunnel.")
        else:
            say("Choisissez 1 ou 2.", "Choose 1 or 2.")


def mount_at(path):
    data = json.loads(output("/usr/bin/findmnt", "--json", "--target", str(path),
                             "--output", "TARGET,SOURCE,FSTYPE"))
    return data["filesystems"][0]


def collect_storage():
    say("Disques et montages visibles par Linux. ROTA 0 signifie que Linux voit un disque non rotatif.",
        "Disks and mount points visible to Linux. ROTA 0 means Linux sees a non-rotating device.")
    run("/usr/bin/lsblk", "-o", "NAME,TYPE,ROTA,SIZE,FSTYPE,MOUNTPOINTS")
    say("Pour un disque déjà monté, indiquez un dossier dédié, par exemple /mnt/ssd/releves.",
        "For an already mounted disk, enter a dedicated directory such as /mnt/ssd/readings.")
    while True:
        value = prompt("Dossier de données", "Data directory", str(DEFAULT_DATA))
        path = Path(value)
        try:
            if (not re.fullmatch(r"/[a-zA-Z0-9._/-]{2,199}", value)
                    or not path.parent.is_dir() or path.resolve() != path or path == path.parent
                    or path.parts[1] in ("bin", "boot", "dev", "etc", "lib", "proc", "run", "sbin", "sys", "usr")):
                raise ValueError
            mount = mount_at(path if path.exists() else path.parent)
            if (mount["fstype"] not in LOCAL_FILESYSTEMS or path == Path(mount["target"])
                    or (path.parts[1] in ("mnt", "media", "srv") and mount["target"] == "/")):
                raise ValueError
            print(f'{mount["source"]} · {mount["target"]} · {mount["fstype"]}', flush=True)
            return path, Path(mount["target"])
        except (ValueError, OSError, subprocess.CalledProcessError):
            say("Choisissez un chemin absolu dédié, sans espaces, sur un disque local Linux déjà accessible. Le dossier parent doit exister.",
                "Choose a dedicated absolute path without spaces on a local Linux filesystem. Its parent directory must already exist.")


def collect_password():
    say("Choisissez un mot de passe propre au tableau de bord. Au moins 16 caractères. La saisie est masquée.",
        "Choose a password for this dashboard. Use at least 16 characters. Your input is hidden.")
    while True:
        password = getpass.getpass(tr("Mot de passe web › ", "Web password › "))
        if (len(password) < 16 or len(password.encode("utf-8")) > 72
                or password != password.strip() or not password.isprintable()):
            say("Utilisez 16 caractères minimum, au maximum 72 octets, sans espaces aux extrémités.",
                "Use at least 16 characters and at most 72 bytes, with no leading or trailing spaces.")
            continue
        if password == getpass.getpass(tr("Confirmez le mot de passe › ", "Confirm password › ")):
            return password
        say("Les deux saisies diffèrent.", "The two passwords differ.")


def collect_settings():
    origin = collect_origin()
    data_dir, mount_point = collect_storage()
    name = prompt("Nom affiché sur le tableau de bord", "Name shown on the dashboard", "Local Readings Kit")
    while len(name) > 64 or not name.isprintable():
        name = prompt("Nom affiché, 64 caractères maximum", "Dashboard name, up to 64 characters",
                      "Local Readings Kit")
    user = prompt("Identifiant web", "Web username", "admin")
    while not re.fullmatch(r"[a-zA-Z0-9_.-]{1,40}", user):
        user = prompt("Identifiant web (lettres ASCII, chiffres, tiret, point ou underscore)",
                      "Web username (ASCII letters, digits, hyphen, dot or underscore)", "admin")
    return dict(origin=origin, data_dir=str(data_dir), mount_point=str(mount_point), name=name,
                user=user, language=LANGUAGE)


def prepare_caddy_package():
    if APT_MARK.is_file():
        if not MASK.is_symlink() or os.readlink(MASK) != "/dev/null":
            fail("L’état de Caddy a changé depuis la tentative précédente.",
                 "The Caddy service state changed since the previous attempt.")
    else:
        known = output("/usr/bin/systemctl", "show", "--property=LoadState", "--value", "caddy.service")
        if known != "not-found" or MASK.is_symlink() or Path("/etc/caddy/Caddyfile").exists():
            fail("Caddy est déjà configuré sur cette machine. Utilisez un VPS dédié.",
                 "Caddy is already configured on this machine. Use a dedicated VPS.")
        if not CONFIG.exists():
            CONFIG.mkdir()
            CONFIG.chmod(0o755)
        systemctl("mask", "caddy.service")
        APT_MARK.touch(mode=0o600)
    run("/usr/bin/apt-get", "update")
    run("/usr/bin/apt-get", "install", "-y", "caddy", "ca-certificates")


def caddy_config(origin, user, password):
    hashed = run("/usr/bin/caddy", "hash-password", input=password + "\n",
                 capture_output=True, text=True).stdout.strip()
    if not re.fullmatch(r"\$2[aby]\$\d{2}\$[./A-Za-z0-9]{53}", hashed):
        fail("Caddy n’a pas produit une empreinte de mot de passe valide.",
             "Caddy did not return a valid password hash.")
    version = output("/usr/bin/caddy", "version")
    match = re.match(r"v?(\d+)\.(\d+)", version)
    if not match:
        fail("Version de Caddy illisible.", "Cannot identify the Caddy version.")
    directive = "basic_auth" if tuple(map(int, match.groups())) >= (2, 8) else "basicauth"
    binding = "\tbind 127.0.0.1\n" if origin == LOCAL_ORIGIN else ""
    content = (
        "{\n\tadmin off\n}\n\n"
        f"{origin} {{\n"
        f"{binding}"
        f"\t{directive} {{\n\t\t{user} {hashed}\n\t}}\n"
        f"\treverse_proxy 127.0.0.1:{BACKEND_PORT} {{\n"
        "\t\theader_up -Authorization\n"
        "\t}\n"
        "}\n"
    )
    run("/usr/bin/caddy", "adapt", "--adapter", "caddyfile", "--config", "/dev/stdin", "--validate",
        input=content, text=True, stdout=subprocess.DEVNULL)
    return content


def prepare_account(data, mount):
    if not path_on_mount(data, mount):
        fail("Le volume des relevés ne correspond plus à la sélection.",
             "The data volume no longer matches your selection.")
    try:
        account = pwd.getpwnam(ACCOUNT)
    except KeyError:
        run("/usr/sbin/useradd", "--system", "--user-group", "--no-create-home",
            "--home-dir", "/nonexistent", "--shell", "/usr/sbin/nologin", ACCOUNT)
        account = pwd.getpwnam(ACCOUNT)
    if account.pw_shell != "/usr/sbin/nologin" or account.pw_dir != "/nonexistent" or account.pw_uid == 0:
        fail("Le compte Linux réservé est déjà utilisé.", "The reserved Linux account is already in use.")
    if data.exists():
        info = data.stat()
        if not data.is_dir() or info.st_uid != account.pw_uid or stat.S_IMODE(info.st_mode) != 0o700:
            fail("Ce dossier existe. Choisissez un nouveau dossier dédié.",
                 "That path already exists. Choose a new dedicated directory.")
    else:
        data.mkdir(mode=0o700)
        os.chown(data, account.pw_uid, account.pw_gid)
    run("/usr/sbin/runuser", "-u", ACCOUNT, "--", "/usr/bin/test", "-w", str(data))


def path_on_mount(data, mount):
    target = data if data.exists() else data.parent
    return Path(mount_at(target)["target"]) == mount and data.resolve() == data


def unit_content(config):
    data = config["data_dir"]
    mount = config["mount_point"]
    name = json.dumps(config["name"].replace("%", "%%"), ensure_ascii=False)
    return f"""[Unit]
Description=Local Readings Kit
After=network-online.target
Wants=network-online.target
RequiresMountsFor={data}
AssertPathIsMountPoint={mount}
StartLimitIntervalSec=60
StartLimitBurst=3

[Service]
User={ACCOUNT}
Group={ACCOUNT}
WorkingDirectory={APP}/app
Environment=PYTHONDONTWRITEBYTECODE=1
ExecStart=:/usr/bin/python3 -B -m readings_kit setup --db {data}/installation.sqlite3 --port {BACKEND_PORT} --origin {config["origin"]} --instance-name {name}
ExecStartPost=/usr/bin/python3 -I {APP}/manage.py ready {config["origin"]}
KillSignal=SIGINT
TimeoutStopSec=35
Restart=on-failure
RestartSec=5
UMask=0077
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=strict
ProtectHome=read-only
ReadWritePaths={data}

[Install]
WantedBy=multi-user.target
"""


def protected_file(path, text, mode=0o644, group=0):
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, "w") as file:
            os.fchown(file.fileno(), 0, group)
            os.fchmod(file.fileno(), mode)
            file.write(text)
    except BaseException:
        path.unlink()
        raise


def proxy_ready(origin):
    deadline = monotonic() + 8
    port, expected = (8765, 401) if origin == LOCAL_ORIGIN else (80, 308)
    while monotonic() < deadline:
        try:
            with closing(HTTPConnection("127.0.0.1", port, timeout=1)) as client:
                client.request("GET", "/api/setup", headers={"Host": urlsplit(origin).netloc})
                with client.getresponse() as response:
                    if response.status == expected:
                        return
        except OSError:
            pass
        sleep(0.3)
    fail("L’accès protégé ne répond pas. Consultez sudo journalctl -u caddy -n 50.",
         "The protected entry point did not respond. Check sudo journalctl -u caddy -n 50.")


def install(config, password):
    data = Path(config["data_dir"])
    mount = Path(config["mount_point"])
    origin = config["origin"]
    ports = (BACKEND_PORT, 8765) if origin == LOCAL_ORIGIN else (BACKEND_PORT, 80, 443)
    if occupied := busy_ports(*ports):
        fail(f"Ports déjà utilisés sur ce VPS : {sorted(occupied)}.",
             f"Ports already in use on this VPS: {sorted(occupied)}.")
    prepare_caddy_package()
    caddy = caddy_config(origin, config["user"], password)
    prepare_account(data, mount)
    files = []
    app_created = False
    unmasked = False
    try:
        APP.mkdir()
        app_created = True
        APP.chmod(0o755)
        app_package = APP / "app" / "readings_kit"
        app_package.parent.mkdir()
        app_package.parent.chmod(0o755)
        shutil.copytree(ROOT / "readings_kit", app_package,
                        ignore=shutil.ignore_patterns("__pycache__", "._*", ".DS_Store"))
        for directory, _, names in os.walk(app_package):
            Path(directory).chmod(0o755)
            for name in names:
                (Path(directory) / name).chmod(0o644)
        shutil.copyfile(Path(__file__).with_name("manage.py"), APP / "manage.py")
        (APP / "manage.py").chmod(0o644)
        MANAGER.parent.mkdir(mode=0o755, exist_ok=True)
        CADDY_DROPIN.parent.mkdir(mode=0o755, exist_ok=True)
        def add_file(path, text, mode=0o644, group=0):
            protected_file(path, text, mode, group)
            files.append(path)

        add_file(MANAGER, f'#!/bin/sh\nexec /usr/bin/python3 -I {APP}/manage.py "$@"\n', 0o755)
        add_file(UNIT, unit_content(config))
        add_file(CADDYFILE, caddy, 0o640, pwd.getpwnam("caddy").pw_gid)
        add_file(CADDY_DROPIN, f"""[Unit]
After={SERVICE}
Wants={SERVICE}

[Service]
ExecStart=
ExecStart=/usr/bin/caddy run --config {CADDYFILE} --adapter caddyfile
ExecReload=
""")
        systemctl("unmask", "caddy.service")
        unmasked = True
        systemctl("daemon-reload")
        systemctl("start", SERVICE)
        systemctl("start", "caddy.service")
        proxy_ready(origin)
        systemctl("enable", SERVICE, "caddy.service")
        add_file(STATE, json.dumps(config, ensure_ascii=False, indent=2) + "\n", 0o600)
        APT_MARK.unlink()
    except BaseException:
        if unmasked:
            subprocess.run(("/usr/bin/systemctl", "disable", "--now", "caddy.service", SERVICE), check=False)
            subprocess.run(("/usr/bin/systemctl", "mask", "caddy.service"), check=False)
        for file in reversed(files):
            file.unlink(missing_ok=True)
        if app_created:
            shutil.rmtree(APP)
        subprocess.run(("/usr/bin/systemctl", "daemon-reload"), check=False)
        raise


def instructions(config):
    origin = config["origin"]
    say("Services installés, collecte active après redémarrage.", "Services installed. Collection starts on reboot.")
    say(f'Identifiant web : {config["user"]}', f'Web username: {config["user"]}')
    if origin == LOCAL_ORIGIN:
        say("Dans un autre terminal de votre ordinateur, reprenez l’identifiant et l’adresse SSH de votre VPS.",
            "In a new terminal on your computer, use the SSH username and address for your VPS.")
        print("ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:8765:127.0.0.1:8765 UTILISATEUR@SERVEUR"
              if LANGUAGE == "fr" else
              "ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:8765:127.0.0.1:8765 USER@SERVER")
    else:
        opener = build_opener(ProxyHandler({}))
        try:
            with opener.open(origin + "/api/setup", timeout=4):
                fail("Auth manquante. Arrêtez Caddy et vérifiez son état.",
                     "Authentication missing. Stop Caddy and check its configuration.")
        except HTTPError as exc:
            if exc.code != 401:
                say("HTTPS à confirmer. Consultez sudo journalctl -u caddy -n 50.",
                    "Check HTTPS from your browser. See sudo journalctl -u caddy -n 50.")
        except (URLError, OSError):
            say("Le certificat HTTPS peut prendre un moment. Vérifiez le DNS et les ports si l’adresse reste indisponible.",
                "HTTPS certificate issuance can take a moment. Check DNS and inbound ports if the address stays unavailable.")
    say(f"Ouvrez {origin}/ dans un navigateur et choisissez Simulation.",
        f"Open {origin}/?lang=en in a browser and choose Simulator.")
    say(f'Données : {config["data_dir"]}', f'Data directory: {config["data_dir"]}')


def main():
    os.umask(0o077)
    if not sys.stdin.isatty() or os.geteuid() != 0:
        fail("Lancez install.sh avec sudo dans un terminal interactif.",
             "Run install.sh with sudo from an interactive terminal.")
    descriptor = os.open(LOCK, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor) as lock:
        info = os.fstat(lock.fileno())
        if info.st_uid != 0 or not stat.S_ISREG(info.st_mode) or info.st_mode & 0o022:
            fail("Permissions invalides sur le verrou de l’installateur.",
                 "Unsafe permissions on the installer lock.")
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if STATE.exists():
            config = json.loads(STATE.read_text())
            instructions(config)
            return
        if any(path.exists() or path.is_symlink() for path in (APP, CADDYFILE, CADDY_DROPIN, UNIT, MANAGER)):
            fail("Une installation partielle ou des fichiers existants demandent une vérification manuelle.",
                 "A partial installation or existing files need a manual check.")
        config = collect_settings()
        password = collect_password()
        say("L’installation ajoute Caddy et active les deux services au démarrage.",
            "Setup installs Caddy and starts both services on boot.")
        if prompt("Installer maintenant ? [o/N]", "Install now? [y/N]").lower() not in ("o", "y"):
            say("Installation annulée.", "Installation cancelled.")
            return
        install(config, password)
        instructions(config)


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        say("Installation interrompue.", "Installation interrupted.")
        sys.exit(1)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"{tr('Erreur', 'Error')} — {error}", file=sys.stderr)
        sys.exit(1)
