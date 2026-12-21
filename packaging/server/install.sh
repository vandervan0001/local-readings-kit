#!/usr/bin/env bash
set -euo pipefail

language=fr
case "${1:-}" in
    "") ;;
    --lang) language="${2:-}" ;;
    -h|--help)
        printf 'Usage: sudo bash packaging/server/install.sh [--lang fr|en]\n'
        exit 0 ;;
    *) printf 'Usage: sudo bash packaging/server/install.sh [--lang fr|en]\n' >&2; exit 2 ;;
esac
if [[ "$language" != fr && "$language" != en ]] || [[ $# -gt 2 ]]; then
    printf 'Usage: sudo bash packaging/server/install.sh [--lang fr|en]\n' >&2
    exit 2
fi

message() {
    if [[ "$language" == fr ]]; then printf '%s\n' "$1"; else printf '%s\n' "$2"; fi
}

if [[ $EUID != 0 || ! -t 0 ]]; then
    message 'Relancez cette commande avec sudo dans votre session SSH interactive.' 'Run this command with sudo in your interactive SSH session.' >&2
    exit 1
fi
if [[ ! -d /run/systemd/system || ! -r /etc/os-release ]]; then
    message 'Cet installateur exige Debian ou Ubuntu avec systemd.' 'This installer requires Debian or Ubuntu with systemd.' >&2
    exit 1
fi
. /etc/os-release
case "$ID:$VERSION_ID" in
    debian:12|debian:13|ubuntu:24.04) ;;
    *)
        message 'Systèmes prévus : Debian 12/13 et Ubuntu 24.04 LTS.' 'Target systems: Debian 12/13 and Ubuntu 24.04 LTS.' >&2
        exit 1 ;;
esac

if ! /usr/bin/python3 -I -c 'import sys; assert sys.version_info >= (3, 11)' 2>/dev/null; then
    message 'Installation de Python depuis les dépôts du système.' 'Installing Python from the system package repositories.'
    apt-get update
    apt-get install -y python3
fi

installer="$(cd -- "$(dirname -- "$0")" && pwd -P)/install.py"
exec /usr/bin/python3 -I "$installer" "$language"
