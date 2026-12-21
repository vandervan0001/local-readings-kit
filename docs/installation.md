# Installer Local Readings Kit sans terminal

[English](install.md) · [Guide général](../README.md)

Ouvrez les [versions publiées sur GitHub](https://github.com/vandervan0001/local-readings-kit/releases). Sous **Assets** de la version 0.3.0, cherchez le fichier de votre système. S’il manque, l’installateur correspondant n’est pas disponible pour cette version. Les archives **Source code** contiennent le code à lancer depuis un terminal.

## Mac avec puce Apple

Le paquet Mac inclut Python. Sa signature Developer ID a été vérifiée. [Gatekeeper](https://support.apple.com/fr-fr/guide/security/sec5599b66df/web) a refusé le paquet sans notarisation Apple. Le téléchargement Mac reste indisponible. Le [démarrage manuel](../README.md#démarrage-manuel-à-partir-des-sources) reste possible avec Python.

## Windows x64

1. Ouvrez `Local-Readings-Kit-0.3.0-windows-x64-setup.exe`. L’installateur n’est pas signé. Si [Windows bloque le fichier](https://learn.microsoft.com/fr-fr/windows/apps/package-and-deploy/smartscreen-reputation), arrêtez l’installation.
2. Choisissez **Français** et suivez les instructions. L’installation inclut Python et ne nécessite pas de droits administrateur.
3. Lancez **Local Readings Kit** depuis le raccourci du bureau.

## Debian 12 ou version ultérieure et Ubuntu 24.04

Utilisez un ordinateur avec une interface graphique et un gestionnaire de paquets `.deb`. Une connexion Internet permet au gestionnaire d’installer les composants manquants (Python 3.11 ou plus récent, `python3-tk`, `xdg-utils`).

1. Ouvrez `local-readings-kit_0.3.0_all.deb` avec le gestionnaire de paquets.
2. Cliquez sur **Installer** et acceptez les dépendances proposées.
3. Ouvrez **Local Readings Kit** depuis le menu des applications.

## Afficher une première mesure

Gardez la petite fenêtre de l’application ouverte pendant la collecte. Le tableau de bord s’ouvre dans votre navigateur à une adresse locale sur `127.0.0.1`. Le port peut changer à chaque lancement. Pour rouvrir l’onglet, cliquez sur **Ouvrir le tableau de bord**.

Dans **Nouvel appareil**, choisissez **Simulation** puis **Continuer**. Gardez les valeurs proposées. Cliquez sur **Tester la lecture**, puis sur **Enregistrer**. Une carte affiche la température fictive de l’atelier. Pour ajouter du matériel, suivez [les instructions pour votre appareil](assistant.md#ajouter-un-appareil-réel) dans l’onglet déjà ouvert.

Dans la petite fenêtre, cliquez sur **Sauvegarder** et choisissez un nom de fichier encore libre. **Quitter** arrête la collecte. Le kit ne laisse aucun service actif après la fermeture de l’application.

## Retrouver ses données

Cliquez sur **Dossier des données** pour retrouver le fichier `installation.sqlite3` contenant les réglages et les relevés. Les données des versions lancées depuis un terminal restent à leur emplacement initial.

| Système | Dossier |
| --- | --- |
| macOS | `~/Library/Application Support/Local Readings Kit` |
| Windows | `%LOCALAPPDATA%\Local Readings Kit` |
| Linux | `~/.local/share/local-readings-kit` par défaut, ou `$XDG_DATA_HOME/local-readings-kit` si la variable indique un chemin absolu |

### Restaurer une sauvegarde du kit

1. Cliquez sur **Dossier des données** et gardez le dossier ouvert. Cliquez sur **Quitter** dans le kit.
2. Remontez d’un niveau dans le gestionnaire de fichiers. Renommez le dossier de données entier en ajoutant `-ancien`. Conservez-le avec tous ses fichiers.
3. Créez un dossier vide qui reprend le nom initial. Copiez-y votre propre sauvegarde de l’assistant et nommez la copie `installation.sqlite3`. Vérifiez l’extension.
4. Relancez le kit et vérifiez les points et l’historique. La collecte reprend aux adresses enregistrées. Si nécessaire, quittez, renommez le nouveau dossier et redonnez son nom d’origine au dossier conservé.
