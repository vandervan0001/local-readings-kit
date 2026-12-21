"""Command-line entry point."""

import argparse
from pathlib import Path
import sqlite3
import sys
from threading import Event, Thread
import time

from .sources import collect, load_config
from .store import Store, copy_database
from .web import Health, make_server

DEMO = Path(__file__).with_name("demo.toml")


def cycle(store, config, health):
    timestamp = int(time.time())
    rows, errors = collect(config, timestamp)
    store.put(rows)
    health.update(timestamp, errors)
    for error in errors:
        print(error, file=sys.stderr, flush=True)
    return len(rows), errors


def run(config, db, port, demo=False):
    store = Store(db, config)
    if demo and store.empty():
        interval = config["interval_seconds"]
        now = int(time.time())
        rows = []
        for ts in range(now - 6 * 3600, now, interval):
            batch, errors = collect(config, ts)
            if errors:
                raise ValueError("La source de démonstration a échoué")
            rows.extend(batch)
        store.put(rows)
    health = Health()
    stop = Event()
    server = make_server(store, config, health, port)

    def worker():
        while not stop.is_set():
            try:
                cycle(store, config, health)
            except (OSError, sqlite3.Error, ValueError) as exc:
                health.update(int(time.time()), [str(exc)])
                print(f"Collecte : {exc}", file=sys.stderr, flush=True)
            stop.wait(config["interval_seconds"])

    thread = Thread(target=worker, name="collector")
    thread.start()
    print(f"Tableau de bord http://127.0.0.1:{server.server_address[1]}/", flush=True)
    try:
        server.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        thread.join()
        server.server_close()


def main():
    parser = argparse.ArgumentParser(description="Tableau de bord local de relevés")
    sub = parser.add_subparsers(dest="command", required=True)
    demo = sub.add_parser("demo", help="Démarrer avec des données fictives")
    demo.add_argument("--db", default="data/demo.sqlite3")
    demo.add_argument("--port", type=int, default=8765)
    serve = sub.add_parser("serve", help="Collecter et afficher les mesures configurées")
    serve.add_argument("--config", required=True)
    serve.add_argument("--db", default="data/readings.sqlite3")
    serve.add_argument("--port", type=int, default=8765)
    once = sub.add_parser("collect", help="Effectuer une collecte sans serveur")
    once.add_argument("--config", required=True)
    once.add_argument("--db", default="data/readings.sqlite3")
    backup = sub.add_parser("backup", help="Créer une sauvegarde SQLite cohérente")
    backup.add_argument("--db", required=True)
    backup.add_argument("--output", required=True)
    restore = sub.add_parser("restore", help="Restaurer vers une nouvelle base")
    restore.add_argument("--input", required=True)
    restore.add_argument("--db", required=True)
    args = parser.parse_args()
    try:
        if args.command == "backup":
            copy_database(args.db, args.output)
            print(f"Sauvegarde créée : {args.output}")
        elif args.command == "restore":
            copy_database(args.input, args.db)
            print(f"Base restaurée : {args.db}")
        else:
            config = load_config(DEMO if args.command == "demo" else args.config)
            if args.command == "collect":
                count, errors = cycle(Store(args.db, config), config, Health())
                print(f"{count} relevé(s) enregistré(s)")
                return 1 if errors else 0
            if not 0 <= args.port <= 65535:
                raise ValueError("Port invalide")
            run(config, args.db, args.port, args.command == "demo")
    except (OSError, ValueError, sqlite3.Error) as exc:
        print(f"Erreur : {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
