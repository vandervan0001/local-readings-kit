# Installer Local Readings Kit sur un serveur Linux

[English](server.md) · [Retour au README](../README.md)

Le kit collecte les relevés sur le serveur, même quand votre ordinateur est éteint. Vous créez les appareils et les points de mesure depuis votre navigateur.

## 1. Préparer le serveur

Choisissez un serveur neuf sous Debian 12 ou 13, ou sous Ubuntu 24.04 LTS, avec `systemd` et un compte qui peut utiliser `sudo`. Réservez les accès SSH de ce VPS dédié à des administrateurs de confiance. Prévoyez une connexion Internet pour installer les paquets. Gardez sous la main l’adresse IP du serveur et le nom du compte SSH fournis par votre hébergeur.

Sur votre ordinateur, ouvrez Terminal ou PowerShell. Remplacez `utilisateur` et `ADRESSE_DU_SERVEUR` par les valeurs de votre hébergeur.

```sh
ssh utilisateur@ADRESSE_DU_SERVEUR
```

À la première connexion, si SSH affiche une empreinte, comparez-la à celle indiquée dans la console de votre hébergeur avant de l’accepter.

## 2. Lancer l’installation guidée

Sur le serveur, collez ces commandes. Elles téléchargent les sources sur GitHub et lancent l’installateur. Elles ciblent la préversion serveur.

```sh
sudo apt-get update
sudo apt-get install -y git ca-certificates
git clone --depth 1 --branch v0.4.0-server.1 https://github.com/vandervan0001/local-readings-kit.git
cd local-readings-kit
sudo bash packaging/server/install.sh --lang fr
```

Choisissez l’accès au tableau de bord puis donnez-lui un nom et créez son compte administrateur. Choisissez un mot de passe unique de 16 caractères minimum. Ce sont les identifiants de votre navigateur. Ils sont distincts du compte SSH et des mots de passe éventuels des capteurs.

Pour le stockage, validez `/var/lib/local-readings-kit` si le disque système vous convient. Pour utiliser un SSD séparé, rattachez-le au serveur et montez-le dans Linux au préalable. L’installateur affiche les disques et les montages vus par Linux. Sur un VPS, le disque peut être virtuel. Indiquez un chemin sans espaces dont le dossier parent existe déjà. Si votre SSD est monté sur `/mnt/mesures`, saisissez par exemple `/mnt/mesures/local-readings-kit`. Configurez un montage persistant, par exemple dans `/etc/fstab`. Le volume doit être disponible quand systemd lance le kit. Si le montage arrive plus tard, lancez `sudo systemctl start local-readings-kit` une fois le volume disponible.

| Accès | Quand le choisir |
| --- | --- |
| **Tunnel SSH** | Vous accédez au tableau de bord depuis votre ordinateur et vous disposez déjà d’un accès SSH au serveur. Aucun domaine requis. |
| **HTTPS** | Vous souhaitez ouvrir le tableau de bord directement depuis un navigateur. Il faut un sous-domaine que vous contrôlez et un accès entrant sur les ports TCP 80 et 443. |

Pour **HTTPS**, créez un enregistrement DNS `A` pour le sous-domaine, par exemple `releves.example.org`, vers l’IPv4 de votre serveur. Si vous ajoutez un enregistrement `AAAA`, il doit pointer vers l’IPv6 du même serveur. Autorisez les ports TCP 80 et 443 dans le pare-feu de l’hébergeur et, s’il est actif, dans celui du serveur. Caddy demande et renouvelle le certificat. [Guide HTTPS de Caddy](https://caddyserver.com/docs/automatic-https). Prévoyez un serveur où ces ports sont libres.

## 3. Ouvrir le tableau de bord

**Tunnel SSH.** Ouvrez un second terminal sur votre ordinateur. Exécutez la commande ci-dessous avec les mêmes valeurs que pour la connexion initiale. Laissez ce terminal ouvert pendant l’utilisation du tableau de bord.

```sh
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:8765:127.0.0.1:8765 utilisateur@ADRESSE_DU_SERVEUR
```

Ouvrez [http://127.0.0.1:8765/](http://127.0.0.1:8765/) sur votre ordinateur. Si votre hébergeur utilise un autre port SSH, ajoutez à la commande le même paramètre `-p` que pour votre connexion habituelle.

**HTTPS.** Ouvrez l’adresse `https://` affichée par l’installateur, avec votre propre nom de domaine.

Dans les deux cas, saisissez les identifiants du tableau de bord quand le navigateur les demande. Vous pouvez fermer la session SSH utilisée pour installer le kit. Le service continue à collecter et redémarre avec le serveur.

## 4. Enregistrer un premier point

1. Dans **Nouvel appareil**, choisissez **Simulation**, gardez « Atelier » et cliquez sur **Continuer**.
2. Gardez la mesure **Température** et les valeurs proposées. Cliquez sur **Tester la lecture**, puis sur **Enregistrer**.
3. La carte affiche la première mesure. Pour ajouter un point, cliquez sur **Nouveau point**, choisissez l’appareil et suivez l’assistant.
4. Sous **Historique**, choisissez l’appareil, la mesure et la période. Le serveur enregistre les relevés toutes les 30 secondes. Une période de consultation peut couvrir jusqu’à 31 jours. **Exporter en CSV** télécharge les relevés de la période sélectionnée.

Pour utiliser une prise Shelly ou un compteur Modbus TCP, le **serveur** doit pouvoir joindre l’adresse privée de l’appareil, par exemple via un VPN autorisé. Gardez les appareils sur leur réseau privé et suivez le [guide de configuration](assistant.md#ajouter-un-appareil-réel). Après un redémarrage, ressaisissez le mot de passe d’une prise qui en exige un avec **Reconnecter**.

## 5. Sauvegarder et restaurer

La sauvegarde SQLite contient les points et leurs relevés. Choisissez un nom de fichier libre, puis conservez une copie sur un autre support protégé.

```sh
sudo install -d -m 0700 /var/backups/local-readings-kit
sudo local-readings-server backup /var/backups/local-readings-kit/installation-01.sqlite3
```

Restaurez uniquement vos propres sauvegardes, car le kit reprend la collecte aux adresses enregistrées. La commande de restauration conserve la base précédente. Après la commande, ouvrez le tableau de bord et vérifiez les points et leur historique.

```sh
sudo local-readings-server restore /var/backups/local-readings-kit/installation-01.sqlite3
```

## Vérifications

Le parcours SSH a été testé sur Ubuntu 24.04 LTS ARM64 en machine virtuelle, avec un second disque ext4. Les essais ont couvert la création de points dans Chrome, l’historique, l’export CSV, la sauvegarde et la restauration. Le parcours HTTPS a été testé avec une autorité de certification de test. Le DNS et l’émission d’un certificat public restent à vérifier sur un domaine réel.

## Dépannage

| Symptôme | Vérification |
| --- | --- |
| Le navigateur ne répond pas en mode SSH | Laissez le terminal du tunnel ouvert et vérifiez que SSH ne signale pas un port local occupé. |
| Le certificat HTTPS ne s’affiche pas | Vérifiez les enregistrements DNS et l’accès entrant sur les ports 80 et 443. Consultez le journal Caddy. |
| Le disque de données manque | Exécutez `findmnt --target /chemin/des/releves` et vérifiez le montage. Montez le bon disque, puis lancez `sudo systemctl start local-readings-kit`. |
| Une mesure réelle reste absente | Vérifiez la route privée depuis le serveur, l’adresse de l’appareil et ses identifiants, puis relancez **Tester la lecture**. |
| Le serveur manque d’espace | Lancez `df -h` sur le serveur et vérifiez le volume qui contient le dossier de données. |

```sh
sudo systemctl status local-readings-kit caddy --no-pager
sudo journalctl -u local-readings-kit -u caddy -n 60 --no-pager
```
