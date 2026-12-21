# Créer son premier point de mesure

[English](setup.md) · [Installer le kit](../README.md)

Un **point** correspond à une mesure d’un appareil, par exemple la température.

## Essayer sans matériel

Sous Linux ou macOS, avec Python 3.11 ou plus récent, ouvrez un terminal dans le dossier qui contient le README. Lancez le kit et gardez le terminal ouvert.

```sh
python3 -m readings_kit
```

1. Ouvrez [le tableau de bord](http://127.0.0.1:8765/) sur cet ordinateur. Au premier démarrage, **Nouvel appareil** s’ouvre directement. Par la suite, cliquez sur **+ Nouvel appareil**.
2. Cliquez sur **Simulation**, gardez le nom « Atelier » puis cliquez sur **Continuer**.
3. Nommez le point « Température ». Saisissez `°C`, un minimum de `18` et un maximum de `24`.
4. Cliquez sur **Tester la lecture**. Vérifiez que la valeur est comprise entre 18 et 24 °C, puis cliquez sur **Enregistrer**. Au-delà de deux minutes, refaites le test.
5. La carte affiche la température simulée. Pour ajouter l’humidité, cliquez sur **Nouveau point**, choisissez « Atelier » et nommez le point « Humidité ». Utilisez `%` avec des limites de `40` et `60`. Testez puis enregistrez.

Pour arrêter la collecte, appuyez sur Ctrl+C dans le terminal. Relancez la même commande depuis le même dossier pour retrouver vos points. Si le port est occupé, lancez `python3 -m readings_kit setup --port 8766 --db data/installation.sqlite3` et ouvrez [le port 8766](http://127.0.0.1:8766/).

## Ajouter un appareil réel

Cliquez sur **Nouvel appareil**, choisissez la source et confirmez votre autorisation de lecture. Comparez le résultat du test à l’affichage de l’appareil avant d’enregistrer. Ces parcours restent à vérifier sur du matériel physique.

Le kit ne balaie pas le réseau et ne modifie aucun réglage réseau. Si l’adresse IP change, utilisez **Reconnecter** pour le même appareil. Pour un autre appareil, créez une fiche distincte afin de séparer les historiques.

### Sonde DS18B20 sous Linux

Exécutez `ls /sys/bus/w1/devices/` dans un second terminal. Utilisez l’identifiant complet qui commence par `28-`. S’il manque, vérifiez [la détection de la sonde](materiel.md) avant de poursuivre. Le [pilote Linux](https://docs.kernel.org/w1/slaves/w1_therm.html) fournit la température.

### Prise Shelly Plus avec mesure de consommation

Relevez l’IPv4 privée de la prise dans la liste des appareils du routeur. Saisissez-la sans `http://` et gardez le port `80` sauf indication contraire. Choisissez une [mesure du canal `switch:0`](https://shelly-api-docs.shelly.cloud/gen2/ComponentsAndServices/Switch/) parmi la puissance (W), la tension (V), le courant (A) et l’énergie (Wh).

Si la prise Gen2 ou ultérieure exige un [mot de passe local](https://shelly-api-docs.shelly.cloud/gen2/General/Authentication/), utilisez celui du compte `admin` de la prise. Le kit le garde en mémoire jusqu’à l’arrêt. Au redémarrage, cliquez sur **Reconnecter**, saisissez-le à nouveau, testez puis enregistrez.

### Compteur ou passerelle Modbus TCP

Relevez l’IPv4 privée du compteur ou de sa passerelle Modbus, le port (souvent `502`) et l’identifiant du compteur (Unit ID de 1 à 247). Utilisez la table des registres du fabricant pour remplir le point.

| Champ | Valeur à chercher dans la notice |
| --- | --- |
| Fonction | `03` pour *Holding Registers* ou `04` pour *Input Registers* |
| Adresse | Décalage à partir de zéro |
| Format | Entier non signé `uint16`, entier signé `int16` ou `float32` sur deux registres, mot de poids fort en premier |
| Facteur | Nombre par lequel multiplier la valeur brute |

Dans cet exemple fictif, un compteur indique la température en dixièmes de degré. La fonction `04` lit l’adresse `0` au format `int16`. Avec le facteur `0.1`, la valeur brute `215` donne 21,5 °C.

Vérifiez la numérotation dans la notice. Si les registres sont numérotés à partir de 1, le premier correspond à [l’adresse Modbus](https://www.modbus.org/modbus-specifications) `0`. Si la notice donne déjà le décalage, recopiez-le tel quel.

## Sauvegarder puis retrouver ses points

La sauvegarde SQLite contient les réglages et les relevés, sans mot de passe. Protégez-la et restaurez uniquement vos propres sauvegardes. Depuis le dossier du kit, utilisez des noms de fichiers encore libres.

```sh
mkdir -p backups
python3 -m readings_kit backup --db data/installation.sqlite3 --output backups/installation-01.sqlite3
python3 -m readings_kit restore --input backups/installation-01.sqlite3 --db data/restored.sqlite3
```

Arrêtez la collecte initiale avec Ctrl+C, puis lancez la copie. Vérifiez vos points et leur historique.

```sh
python3 -m readings_kit setup --db data/restored.sqlite3
```
