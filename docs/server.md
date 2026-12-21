# Install Local Readings Kit on a Linux server

[Français](serveur.md) · [Back to the README](../README.en.md)

The kit collects readings on the server while your computer is off. You add devices and measurement points in your browser.

## 1. Prepare the server

Choose a fresh server running Debian 12 or 13, or Ubuntu 24.04 LTS, with `systemd` and an account that can use `sudo`. Use a dedicated VPS and restrict SSH access to trusted administrators. The server needs Internet access to install packages. Have the server IP address and the SSH username from your hosting provider ready.

Open Terminal or PowerShell on your computer. Replace `username` and `SERVER_ADDRESS` with the values from your provider.

```sh
ssh username@SERVER_ADDRESS
```

On your first connection, if SSH displays a fingerprint, compare it with the fingerprint in your provider’s console before accepting.

## 2. Run the guided installer

On the server, paste these commands. They download the source from GitHub and start the installer. They select the server preview.

```sh
sudo apt-get update
sudo apt-get install -y git ca-certificates
git clone --depth 1 --branch v0.4.0-server.1 https://github.com/vandervan0001/local-readings-kit.git
cd local-readings-kit
sudo bash packaging/server/install.sh --lang en
```

Choose how you want to reach the dashboard, give the dashboard a name, then choose one administrator username and password. Use a unique password of at least 16 characters. You’ll enter these in your browser. Your SSH account and any device passwords are separate.

Accept `/var/lib/local-readings-kit` to store readings on the system disk. To use a separate SSD, attach it to the server and mount it in Linux first. The installer lists disks and mount points as seen by Linux. A VPS may report a virtual device. Enter a dedicated path without spaces, where the parent folder already exists. If your SSD is mounted at `/mnt/readings`, for example, enter `/mnt/readings/local-readings-kit`. Configure a persistent mount, for example in `/etc/fstab`. The disk must be available when systemd starts the kit. If it mounts later, run `sudo systemctl start local-readings-kit` once the disk is available.

| Access | When to choose it |
| --- | --- |
| **SSH tunnel** | You use the dashboard from your computer and already have SSH access. No domain required. |
| **HTTPS** | You want to open the dashboard directly from a browser. You need a subdomain you control and inbound access on TCP ports 80 and 443. |

For **HTTPS**, point the subdomain’s DNS `A` record, for example `readings.example.org`, to the server’s IPv4 address. If you add an `AAAA` record, point it to the same server’s IPv6 address. Allow inbound TCP ports 80 and 443 in the hosting provider’s firewall and in the server firewall if it is active. Caddy requests and renews the certificate. [Caddy HTTPS guide](https://caddyserver.com/docs/automatic-https). Use a server where those ports are available.

## 3. Open the dashboard

**SSH tunnel.** Open a second terminal on your computer. Run the command below with the same values you used for your first connection. Keep the terminal open while using the dashboard.

```sh
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:8765:127.0.0.1:8765 username@SERVER_ADDRESS
```

Open [http://127.0.0.1:8765/?lang=en](http://127.0.0.1:8765/?lang=en) on your computer. If your provider uses a custom SSH port, add the same `-p` option you use to connect.

**HTTPS.** Open the `https://` address printed by the installer, using your own domain. Choose **English** at the top of the dashboard if needed.

When the browser prompts you, enter your dashboard credentials. You can close the SSH session you used for installation. The service keeps collecting and starts again when the server reboots.

## 4. Save your first point

1. In **New device**, choose **Simulator**, keep “Workshop” and click **Continue**.
2. Keep **Temperature** and the suggested values. Click **Test reading**, then **Save**.
3. The card shows your first reading. To add a point, click **New point**, choose the device and follow the prompts.
4. Under **History**, choose the device, measurement and time range. The server records readings every 30 seconds. A history query can cover up to 31 days. **Export CSV** downloads the readings for the selected time range.

To use a Shelly plug or a Modbus TCP meter, the **server** needs a route to the device’s private address, for example over an authorized VPN. Keep the devices on their private network and follow the [setup guide](setup.md#add-a-physical-device). After a reboot, use **Reconnect** to enter the password again if your plug requires one.

## 5. Back up and restore

The SQLite backup contains the points and their readings. Choose a new file name and keep a copy on a separate, protected drive.

```sh
sudo install -d -m 0700 /var/backups/local-readings-kit
sudo local-readings-server backup /var/backups/local-readings-kit/installation-01.sqlite3
```

Restore only your own backups because the kit resumes collecting from the saved addresses. The restore command keeps the previous database. After the command finishes, open the dashboard and check your points and their history.

```sh
sudo local-readings-server restore /var/backups/local-readings-kit/installation-01.sqlite3
```

## Test coverage

The SSH path was tested on an Ubuntu 24.04 LTS ARM64 virtual machine with a second ext4 disk. The checks covered creating points in Chrome, history, CSV export, backup and restore. HTTPS was tested with a test certificate authority. Public DNS and certificate issuance still need a test on a real domain.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| The browser cannot connect in SSH mode | Keep the tunnel terminal open and check for an SSH error about the local port being in use. |
| The HTTPS certificate is unavailable | Check the DNS records and inbound access on ports 80 and 443. Look at the Caddy log. |
| The data disk is missing | Run `findmnt --target /path/to/readings` and check it points to the selected mount. Mount the right disk, then run `sudo systemctl start local-readings-kit`. |
| A device still shows a missing reading | Check the server’s private route, the device address and its credentials. Run **Test reading** again. |
| The server is running out of disk space | Run `df -h` on the server and check the volume that holds the data directory. |

```sh
sudo systemctl status local-readings-kit caddy --no-pager
sudo journalctl -u local-readings-kit -u caddy -n 60 --no-pager
```
