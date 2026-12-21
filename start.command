#!/bin/sh
# Linux and macOS. Run from the kit directory even when opened from a file manager.
set -eu
cd "$(dirname "$0")"
if ! python3 -c 'import sqlite3, tomllib, sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; then
    printf '%s\n' 'Python 3.11+ et SQLite requis. Voir README.md.' 'Install Python 3.11+ with SQLite. See README.en.md.' >&2
    exit 1
fi
printf '%s\n' 'Gardez cette fenêtre ouverte. Arrêt avec Ctrl+C.' 'Keep this window open. Press Ctrl+C to stop.'
exec python3 -m readings_kit setup --open "$@"
