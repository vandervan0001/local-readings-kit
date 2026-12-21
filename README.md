# Local Readings Kit

[English guide](README.en.md)

Un petit tableau de bord de relevés sur votre ordinateur. Python et SQLite suffisent. Aucun compte, service distant ou abonnement n’est nécessaire.

## Démarrer la démonstration

Prérequis sur Linux ou macOS

- Python 3.11 ou plus récent, avec SQLite.
- Git pour cloner le dépôt.

Sur Debian ou Ubuntu, `sudo apt install git python3` installe les prérequis. Sur macOS, installez Python depuis [python.org](https://www.python.org/downloads/) si nécessaire.

Sur la page GitHub du dépôt, copiez l’URL proposée par **Code**. Remplacez `URL_DU_DEPOT` ci-dessous par cette URL.

```sh
git clone URL_DU_DEPOT local-readings-kit
cd local-readings-kit
```

Depuis le dossier du dépôt cloné, lancez

```sh
python3 --version
python3 -m readings_kit demo
```

Ouvrez [http://127.0.0.1:8765](http://127.0.0.1:8765). La première exécution crée une base fictive avec six heures de relevés. De nouvelles valeurs arrivent toutes les 30 secondes. Aucun matériel n’est nécessaire. Arrêtez le programme avec Ctrl+C.

Pour changer de port ou conserver une autre base

```sh
python3 -m readings_kit demo --port 8766 --db data/autre-demo.sqlite3
```

## Utiliser le tableau de bord

Les cartes indiquent la dernière valeur et son heure. Une mesure est marquée périmée après trois intervalles sans nouveau relevé. Une mesure jamais reçue est marquée absente. Une erreur de collecte apparaît au-dessus des cartes.

Le sélecteur en haut de page permet de passer en anglais. Le lien `/?lang=en` ouvre directement cette version. Les libellés personnalisés peuvent fournir un champ facultatif `label_en`.

Choisissez un appareil, une mesure et une période. La période personnalisée accepte au plus 31 jours. Le graphique utilise des moyennes par tranche lorsque la période contient beaucoup de points. Le tableau dépliable donne les points affichés. Le CSV contient les relevés bruts de la sélection, avec des dates UTC et une borne de fin exclue. Les heures à l’écran suivent le fuseau du navigateur.

## Configurer un appareil

La démonstration utilise `readings_kit/demo.toml`. Copiez ce fichier pour créer votre propre configuration fictive, puis modifiez les identifiants, libellés, unités et plages. Chaque appareil possède une liste de mesures. Les identifiants utilisent des minuscules, chiffres, tirets ou underscores, avec 32 caractères maximum.

```sh
cp readings_kit/demo.toml mon-appareil.toml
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

La sauvegarde utilise l’API SQLite et peut être faite pendant la collecte. Choisissez un nom de fichier qui n’existe pas encore.

```sh
mkdir -p backups
python3 -m readings_kit backup --db data/sonde.sqlite3 --output backups/sonde-001.sqlite3
python3 -m readings_kit restore --input backups/sonde-001.sqlite3 --db data/sonde-restauree.sqlite3
python3 -m readings_kit serve --config ma-sonde.toml --db data/sonde-restauree.sqlite3
```

La restauration vérifie l’intégrité SQLite et crée une nouvelle base. Elle refuse d’écraser un fichier. Conservez aussi la configuration correspondante. Pour reprendre la collecte sur la base restaurée, arrêtez d’abord l’ancienne instance. Protégez les sauvegardes et stockez-en une copie sur un autre support. Le système de fichiers de destination doit accepter les liens physiques. Sinon, créez la sauvegarde en local puis copiez le fichier terminé sur le support.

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

Le serveur écoute uniquement sur `127.0.0.1`. Toute personne ou application ayant accès à cet ordinateur peut lire les relevés. Le kit ne fournit pas d’authentification, de TLS ou de service réseau multiutilisateur. Ne l’exposez pas sur Internet. Les fichiers de données et les sauvegardes restent à protéger sur le système.

Le kit ne gère pas encore le démarrage automatique, la rotation des données ou les alertes externes. Surveillez l’espace disque. Les exemples simulés fonctionnent sans matériel. Le parcours DS18B20 est documenté à partir des fiches techniques et testé avec des fichiers simulés. Aucun essai physique sur Raspberry Pi ou mini-PC x86 n’est établi.

## Vérifier les tests

```sh
python3 -m unittest discover -s tests -v
```

Le code et les fichiers graphiques sont originaux. La licence MIT est proposée dans `LICENSE`. Voir [le registre des droits](docs/droits.md) avant publication.
