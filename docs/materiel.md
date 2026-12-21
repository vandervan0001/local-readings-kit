# Sonde DS18B20 sous Linux

Ce parcours utilise le pilote Linux `w1_therm` et son fichier `w1_slave`. Le logiciel vérifie le résultat CRC avant d’enregistrer une température. Il n’effectue aucune écriture sur le bus depuis Python. Le pilote déclenche une conversion lors de la lecture.

## Raspberry Pi avec GPIO

Matériel proposé pour un essai sur table

- Raspberry Pi 4 Model B, alimentation adaptée et Raspberry Pi OS avec Python 3.11 ou plus récent.
- DS18B20 en boîtier TO-92, résistance 4,7 kΩ, fils et plaque de prototypage.

Éteignez et débranchez le Pi avant le câblage. Vérifiez le brochage du boîtier dans la fiche du fabricant. Les couleurs des sondes préassemblées peuvent varier.

| DS18B20 TO-92 | Raspberry Pi 4 |
| --- | --- |
| 1, GND | Broche physique 6, GND |
| 2, DQ | Broche physique 7, GPIO4 |
| 3, VDD | Broche physique 1, 3,3 V |

Placez la résistance de 4,7 kΩ entre DQ et 3,3 V. N’appliquez pas 5 V au GPIO. Utilisez ici une alimentation à trois fils, avec VDD connecté.

Après remise sous tension, lancez `sudo raspi-config`, activez 1-Wire dans les options d’interface et redémarrez si demandé. Le raccordement ci-dessus suppose le GPIO4 par défaut. Vérifiez la présence de la sonde

```sh
ls /sys/bus/w1/devices/
```

Un dossier `28-…` correspond à une sonde de cette famille. Remplacez la valeur `sensor_id` dans votre copie de `examples/w1.toml` par son nom complet. Vérifiez la lecture en remplaçant l’identifiant ci-dessous

```sh
cat /sys/bus/w1/devices/28-000000000000/w1_slave
```

La première ligne doit finir par `YES`. La seconde contient `t=` suivi de la température en millièmes de degré Celsius. Lancez ensuite la commande `collect` du README, puis `serve`. Si la lecture est refusée, vérifiez les permissions du fichier avec l’administrateur. Évitez de lancer le serveur web en tant que root.

## Mini-PC x86

Un mini-PC Linux n’a généralement pas le GPIO du Pi. Le DS9490R est un adaptateur USB vers 1-Wire documenté par Analog Devices et le pilote Linux `ds2490`. Une sonde et un câble compatibles avec cet adaptateur sont nécessaires. Vérifiez le brochage RJ11 du câble auprès du fabricant avant raccordement. N’utilisez pas un port réseau pour ce branchement.

Si le noyau de votre distribution fournit `ds2490` et `w1_therm`, vérifiez que la sonde apparaît dans le même répertoire sysfs. La procédure de configuration du kit est alors identique. Cette combinaison reste une piste à qualifier sur le matériel choisi.

## Sources et niveau de preuve

- [Fiche DS18B20](https://www.analog.com/media/en/technical-documentation/data-sheets/ds18b20.pdf), brochage et alimentation.
- [Résistance de rappel 4,7 kΩ](https://support.analog.com/en-US/knowledgebase/article/000094969).
- [Fiche Raspberry Pi 4](https://pip-assets.raspberrypi.com/categories/545-raspberry-pi-4-model-b/documents/RP-008341-DS-1-raspberry-pi-4-datasheet.pdf), connecteur GPIO.
- [Configuration 1-Wire du Pi](https://www.raspberrypi.com/documentation/computers/configuration.html).
- [Pilote Linux w1_therm](https://docs.kernel.org/w1/slaves/w1_therm.html), format de `w1_slave`.
- [Adaptateur DS9490R](https://www.analog.com/en/products/DS9490R.html) et [pilote Linux ds2490](https://docs.kernel.org/5.16/w1/masters/ds2490.html).

Le parseur est testé sur des fichiers fictifs. Aucun câblage ni essai sur carte réelle n’a été réalisé dans cette version. La longueur du bus et les perturbations peuvent affecter la lecture. Commencez avec un câble court sur table.
