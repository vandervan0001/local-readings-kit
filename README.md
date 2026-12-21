# Local Readings Kit

[English guide](README.en.md)

Créez un tableau de bord de température, d’humidité ou de consommation électrique dans votre navigateur. Les relevés restent dans une base SQLite sur la machine qui exécute le kit. En local, vous pouvez démarrer sans matériel, sans compte et sans installer de paquet Python supplémentaire.

## Installer sans terminal

Téléchargez [l’installateur de votre système](https://github.com/vandervan0001/local-readings-kit/releases/latest) et ouvrez-le par un double-clic. Les fichiers **Source code** sont réservés au démarrage manuel.

- **Windows x64** · ouvrez le fichier `windows-x64-setup.exe` et choisissez votre langue. Python est inclus. Windows peut bloquer cet installateur non signé.
- **Debian ou Ubuntu avec bureau** · ouvrez le fichier `.deb` et cliquez sur **Installer**. Le gestionnaire installe Python et les composants manquants.
- **Mac Apple Silicon** · la vérification Apple reste à terminer. L’installateur Mac n’est pas encore distribué.

Ouvrez **Local Readings Kit**. Le navigateur affiche l’assistant. Choisissez **Simulation** puis **Continuer**, **Tester la lecture** et **Enregistrer**. Gardez la petite fenêtre du kit ouverte pour collecter les mesures.

[Guide d’installation](docs/installation.md) · [Compatibilité testée](docs/installation.md#compatibilité-testée) · [Historique des versions](CHANGELOG.md)

## Installer sur un VPS Linux

L’installateur guidé se lance par SSH. Choisissez un dossier de données, créez votre compte web et ouvrez le tableau de bord dans votre navigateur. Le serveur collecte même lorsque votre navigateur est fermé. [Guide serveur Linux](docs/serveur.md).

## Démarrage manuel à partir des sources

Sur Linux ou macOS, utilisez Python 3.11 ou plus récent avec SQLite. Sous Debian ou Ubuntu, installez au besoin `git` et `python3` avec `sudo apt install git python3`. Sur macOS, [python.org](https://www.python.org/downloads/) fournit un installateur.

[Téléchargez le ZIP](https://github.com/vandervan0001/local-readings-kit/archive/refs/heads/main.zip), décompressez-le et ouvrez un terminal dans le dossier qui contient ce README. Avec Git, vous pouvez aussi cloner le dépôt.

```sh
git clone https://github.com/vandervan0001/local-readings-kit.git
cd local-readings-kit
```

## Créer votre premier point

Lancez `sh start.command` dans le terminal. Sur macOS, vous pouvez aussi double-cliquer sur `start.command` si le système le permet. Gardez le terminal ouvert pendant la collecte.

Si vous préférez lancer Python directement, utilisez les commandes suivantes.

```sh
python3 --version
python3 -m readings_kit setup --open
```

Si le navigateur ne s’ouvre pas, ouvrez [le tableau de bord](http://127.0.0.1:8765/) sur le même ordinateur.

1. Cliquez sur **Simulation**, gardez le nom « Atelier » et cliquez sur **Continuer**.
2. Gardez « Température » et les valeurs proposées. Cliquez sur **Tester la lecture**, puis sur **Enregistrer**.
3. La première carte apparaît. Cliquez sur **+ Nouveau point** pour ajouter l’humidité ou sur **+ Nouvel appareil** pour connecter un autre équipement.

![Choix de la source dans l’assistant](docs/setup-fr.png)

Le [guide pas à pas](docs/assistant.md) explique comment brancher une source de données, ajouter un point et restaurer votre installation. L’assistant accepte une sonde DS18B20 sous Linux, une prise Shelly Plus avec mesure de consommation ou un compteur via Modbus TCP. Utilisez uniquement un appareil dont la lecture vous est autorisée.

Les réglages et les relevés sont dans `data/installation.sqlite3`. Arrêtez avec Ctrl+C et relancez la même commande pour les retrouver. Le mot de passe éventuel de la prise reste en mémoire. Cliquez sur **Reconnecter** après chaque redémarrage pour le saisir à nouveau.

## Voir une démo avec six heures d’historique

Arrêtez l’assistant avec Ctrl+C si le port est déjà occupé. Cette démo utilise une base séparée, `data/demo.sqlite3`.

```sh
python3 -m readings_kit demo
```

Ouvrez [http://127.0.0.1:8765](http://127.0.0.1:8765) sur le même ordinateur. Vous devriez voir trois cartes et six heures de relevés fictifs. La démo ajoute des valeurs toutes les 30 secondes. Gardez le terminal ouvert. Pour arrêter la collecte, appuyez sur Ctrl+C.

![Trois valeurs simulées et six heures de température](docs/demo-fr.png)

Si le port est occupé, utilisez par exemple le port 8766 et ouvrez l’adresse indiquée dans le terminal.

```sh
python3 -m readings_kit demo --port 8766 --db data/autre-demo.sqlite3
```

## Utiliser le tableau de bord

Chaque carte affiche la source, la dernière valeur et son heure. **Absent** signifie qu’aucune valeur n’a été reçue. **Périmé** signale que plus de trois intervalles se sont écoulés sans nouvelle valeur. **Hors ligne** indique que le navigateur ne peut plus vérifier les relevés. La page réessaie automatiquement toutes les dix secondes.

Le sélecteur en haut de page permet de passer en anglais. Le lien `/?lang=en` ouvre directement cette version. Les libellés personnalisés peuvent fournir un champ facultatif `label_en`.

Choisissez un appareil, une mesure et une période de 31 jours maximum. Le graphique regroupe les relevés en moyennes si nécessaire. Le tableau dépliable détaille les points affichés. **Exporter en CSV** télécharge les relevés bruts de la sélection, début inclus et fin exclue. Les heures à l’écran suivent le fuseau du navigateur. Le CSV indique l’heure UTC, la source (`simulated`, `w1`, `shelly` ou `modbus`) et l’unité.

## Configuration manuelle facultative avec un fichier TOML

Arrêtez la démo. Copiez sa configuration, puis ouvrez `mon-appareil.toml` dans un éditeur de texte avant de lancer `serve`. Pour simuler une autre pièce, changez `label`, `label_en` et les limites `low` et `high` de sa température. `interval_seconds` règle le délai entre deux collectes, de 5 à 3 600 secondes. Les identifiants commencent par une lettre minuscule ou un chiffre et acceptent aussi `-` et `_` après le premier caractère, sur 32 caractères maximum.

```sh
cp readings_kit/demo.toml mon-appareil.toml
# Modifiez mon-appareil.toml et enregistrez-le.
python3 -m readings_kit serve --config mon-appareil.toml --db data/mon-appareil.sqlite3
```

Pour une sonde réelle DS18B20, suivez le [guide matériel](docs/materiel.md), puis copiez `examples/w1.toml` et remplacez `sensor_id` par l’identifiant de votre sonde. Utilisez une nouvelle base pour chaque configuration. Le programme refuse de mélanger deux configurations dans une même base, même si seuls les libellés changent.

```sh
cp examples/w1.toml ma-sonde.toml
# Modifier sensor_id dans ma-sonde.toml avant de continuer.
python3 -m readings_kit collect --config ma-sonde.toml --db data/sonde.sqlite3
python3 -m readings_kit serve --config ma-sonde.toml --db data/sonde.sqlite3
```

La commande `collect` effectue une seule lecture et termine avec un code d’erreur si une source échoue. `serve` collecte ensuite à intervalles réguliers. Le programme lit uniquement les fichiers de mesure Linux de la sonde configurée.

## Sauvegarder et restaurer

Pour les points créés dans le navigateur, suivez [la procédure de sauvegarde de l’assistant](docs/assistant.md#sauvegarder-puis-retrouver-ses-points). Les exemples ci-dessous portent sur la démo et le mode manuel.

Vous pouvez sauvegarder pendant la collecte depuis un deuxième terminal ouvert dans le même dossier. Essayez d’abord avec la démo. Chaque destination doit être nouvelle.

```sh
mkdir -p backups data
python3 -m readings_kit backup --db data/demo.sqlite3 --output backups/demo-001.sqlite3
python3 -m readings_kit restore --input backups/demo-001.sqlite3 --db data/demo-restauree.sqlite3
python3 -m readings_kit demo --db data/demo-restauree.sqlite3 --port 8766
```

Ouvrez [la copie restaurée](http://127.0.0.1:8766) et vérifiez que la courbe contient les relevés précédents. La démo ajoute ensuite de nouveaux points. Arrêtez-la avec Ctrl+C.

Pour une sonde, sauvegardez `data/sonde.sqlite3` et conservez aussi `ma-sonde.toml`. Restaurez dans un nouveau fichier et arrêtez l’ancienne instance avant de reprendre la collecte.

```sh
python3 -m readings_kit backup --db data/sonde.sqlite3 --output backups/sonde-001.sqlite3
python3 -m readings_kit restore --input backups/sonde-001.sqlite3 --db data/sonde-restauree.sqlite3
python3 -m readings_kit serve --config ma-sonde.toml --db data/sonde-restauree.sqlite3
```

La sauvegarde et la restauration vérifient l’intégrité SQLite et refusent d’écraser un fichier. Créez la sauvegarde sur un système de fichiers qui accepte les liens physiques. Copiez ensuite le fichier terminé et sa configuration sur un autre support protégé.

## Dépannage

| Symptôme | Vérification |
| --- | --- |
| `python3` introuvable ou version trop ancienne | Installez Python 3.11 ou plus récent depuis votre distribution ou python.org. |
| Port occupé | Ajoutez `--port 8766` à la commande de démarrage. |
| Page inaccessible | Vérifiez que le terminal affiche l’adresse et que le programme tourne. Ouvrez l’adresse sur le même ordinateur. |
| Mesure absente ou périmée | Vérifiez le message du terminal, l’heure système et, pour une sonde, le fichier `w1_slave` indiqué dans le guide matériel. |
| Configuration différente | Choisissez un nouveau chemin `--db`. Gardez l’ancienne base et sa configuration. |
| Sauvegarde refusée | Vérifiez les droits du dossier et choisissez un nom de destination libre. |

## Périmètre et sécurité

Le tableau de bord écoute sur `127.0.0.1`. Toute personne ayant accès à cet ordinateur peut consulter les mesures et configurer des points. Le tableau de bord ne demande pas de mot de passe. Ne l’exposez pas sur Internet. Protégez les bases et les sauvegardes. Ne restaurez que vos propres sauvegardes, car le kit reprend la collecte aux adresses enregistrées.

Réservez les appareils réseau à un réseau privé de confiance. Les mesures transitent en clair. Le kit lit le canal `switch:0` via HTTP sur Shelly et les registres Modbus TCP avec les fonctions 03 ou 04. Les tests utilisent des réponses simulées.

Le kit ne gère pas encore le démarrage automatique, la rotation des données ou les alertes externes. Surveillez l’espace disque. Les exemples simulés fonctionnent sans matériel. Le parcours DS18B20 est documenté à partir des fiches techniques et testé avec des fichiers simulés. Aucun essai physique sur Raspberry Pi ou mini-PC x86 n’est établi.

## Vérifier les tests

```sh
python3 -m unittest discover -s tests -v
```

Les [tests navigateur](KB.md#browser-tests) sont facultatifs. Le kit est publié sous [licence MIT](LICENSE). Voir [les droits et dépendances](docs/droits.md).
