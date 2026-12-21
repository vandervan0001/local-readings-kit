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
    saved = store.put(rows)
    health.update(timestamp, errors)
    for error in errors:
        print(error, file=sys.stderr, flush=True)
    return saved, errors


def run(config, db, port, demo=False):
    if demo and any(device["source"] != "simulated" for device in config["devices"]):
        raise ValueError("Demo history requires simulated devices only.")
    store = Store(db, config)
    if demo and store.empty():
        interval = config["interval_seconds"]
        now = int(time.time())
        rows = []
        for ts in range(now - 6 * 3600, now, interval):
            batch, errors = collect(config, ts)
            if errors:
                raise ValueError("Demo source failed")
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
                print(f"Collection failed. {exc}", file=sys.stderr, flush=True)
            stop.wait(config["interval_seconds"])

    thread = Thread(target=worker, name="collector")
    thread.start()
    print(f"Dashboard http://127.0.0.1:{server.server_address[1]}/", flush=True)
    try:
        server.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        thread.join()
        server.server_close()


def main():
    parser = argparse.ArgumentParser(description="Local readings dashboard")
    sub = parser.add_subparsers(dest="command", required=True)
    demo = sub.add_parser("demo", help="Start with simulated data")
    demo.add_argument("--db", default="data/demo.sqlite3")
    demo.add_argument("--port", type=int, default=8765)
    serve = sub.add_parser("serve", help="Collect and display configured measurements")
    serve.add_argument("--config", required=True)
    serve.add_argument("--db", default="data/readings.sqlite3")
    serve.add_argument("--port", type=int, default=8765)
    once = sub.add_parser("collect", help="Collect once without starting the server")
    once.add_argument("--config", required=True)
    once.add_argument("--db", default="data/readings.sqlite3")
    backup = sub.add_parser("backup", help="Create a consistent SQLite backup")
    backup.add_argument("--db", required=True)
    backup.add_argument("--output", required=True)
    restore = sub.add_parser("restore", help="Restore to a new database")
    restore.add_argument("--input", required=True)
    restore.add_argument("--db", required=True)
    args = parser.parse_args()
    try:
        if args.command == "backup":
            copy_database(args.db, args.output)
            print(f"Backup saved to {args.output}")
        elif args.command == "restore":
            copy_database(args.input, args.db)
            print(f"Database restored to {args.db}")
        else:
            config = load_config(DEMO if args.command == "demo" else args.config)
            if args.command == "collect":
                count, errors = cycle(Store(args.db, config), config, Health())
                print(f"Saved {count} new reading" + ("" if count == 1 else "s"))
                return 1 if errors else 0
            if not 0 <= args.port <= 65535:
                raise ValueError("Invalid port")
            run(config, args.db, args.port, args.command == "demo")
    except (OSError, ValueError, sqlite3.Error) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
