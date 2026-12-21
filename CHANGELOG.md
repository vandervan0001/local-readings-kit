# Historique des versions / Release history

## [0.4.0-server.1](https://github.com/vandervan0001/local-readings-kit/releases/tag/v0.4.0-server.1) · Préversion serveur / Server preview

**Français.** Installation guidée sur un VPS Linux. Accès par tunnel SSH ou HTTPS, identifiant web, choix du dossier SQLite et collecte au démarrage. [Guide serveur](docs/serveur.md).

**English.** Guided installation on a Linux VPS. SSH tunnel or HTTPS access, web credentials, SQLite data directory selection and readings collected after boot. [Server guide](docs/server.md).

## [0.3.0](https://github.com/vandervan0001/local-readings-kit/releases/tag/v0.3.0) · 2026-12-21

**Français.** Installation graphique avec Python embarqué sous Windows x64 et paquet `.deb` sous Linux. Le dossier de données de l’application contient les réglages et les relevés. Les installations lancées depuis le terminal gardent leur dossier de données.

Validation complétée le 21 décembre 2026 sur Windows 10 22H2 et Windows 11 24H2 x64. [Compatibilité testée et limites](docs/installation.md#compatibilité-testée).

**English.** Desktop installation with bundled Python on Windows x64 and a `.deb` package on Linux. The app stores settings and readings in its data folder. Command-line installations keep their existing data folder.

Validation completed on December 21, 2026, on Windows 10 22H2 and Windows 11 24H2 x64. [Tested compatibility and limits](docs/install.md#tested-compatibility).

## [0.2.0](https://github.com/vandervan0001/local-readings-kit/releases/tag/v0.2.0) · 2026-12-21

**Français.** Version à lancer depuis les sources avec Python 3.11 ou plus récent. Assistant de configuration, réglages et relevés sauvegardés ensemble dans SQLite. Le CSV ajoute les colonnes `source` et `unit` après les quatre colonnes d’origine.

**English.** Run from source with Python 3.11 or later. Setup wizard with settings and readings backed up together in SQLite. CSV exports add `source` and `unit` after the original four columns.
