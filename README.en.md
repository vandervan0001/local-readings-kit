# Local Readings Kit

[Guide en français](README.md)

A small dashboard for measurements on your own computer. Python and SQLite are enough. No account, remote service or subscription is required.

## Start the demo

On Linux or macOS, install Python 3.11 or newer with SQLite. You also need Git to clone the repository.

On Debian or Ubuntu, `sudo apt install git python3` installs the prerequisites. On macOS, get Python from [python.org](https://www.python.org/downloads/) if needed.

On the repository’s GitHub page, copy the URL from **Code**. Replace `REPOSITORY_URL` below with that URL.

```sh
git clone REPOSITORY_URL local-readings-kit
cd local-readings-kit
```

From the cloned directory, run

```sh
python3 --version
python3 -m readings_kit demo
```

Open [http://127.0.0.1:8765/?lang=en](http://127.0.0.1:8765/?lang=en). The first run creates a fictional database with six hours of readings. New values arrive every 30 seconds. No hardware is needed. Press Ctrl+C in the terminal to stop.

To use a different port or database

```sh
python3 -m readings_kit demo --port 8766 --db data/another-demo.sqlite3
```

The language selector at the top of the page switches between English and French.

## Use the dashboard

Cards show the latest value and its timestamp. A measurement is stale after three intervals without a new reading. A measurement that has never arrived is marked missing. Collection errors appear above the cards.

Select a device, measurement and period. A custom period can span up to 31 days. For longer selections, the chart shows averages in time buckets. Expand the points table to inspect the displayed values. CSV export contains the raw readings for the selection, with UTC timestamps and an exclusive end time. The browser displays local times.

## Configure a device

The demo configuration is in `readings_kit/demo.toml`. Copy it to create your own simulated configuration. Edit device IDs, labels, units and ranges. Each device has a list of measurements. IDs can contain lowercase letters, digits, hyphens and underscores, up to 32 characters.

```sh
cp readings_kit/demo.toml my-device.toml
python3 -m readings_kit serve --config my-device.toml --db data/my-device.sqlite3
```

An optional `label_en` provides an English label. Without it, the configured `label` is shown in both languages.

For a real DS18B20 probe, follow the [hardware guide](docs/hardware.en.md). Copy `examples/w1.toml` and replace `sensor_id` with your probe’s ID.

```sh
cp examples/w1.toml my-probe.toml
# Edit sensor_id in my-probe.toml before continuing.
python3 -m readings_kit collect --config my-probe.toml --db data/probe.sqlite3
python3 -m readings_kit serve --config my-probe.toml --db data/probe.sqlite3
```

`collect` reads once and exits with an error status if a source fails. `serve` collects at regular intervals. The probe source reads the Linux measurement file for the configured sensor.

Use a new database for each configuration. The kit refuses to mix configurations in one database, including changes to labels or intervals.

## Back up and restore

The backup uses the SQLite API and can run during collection. Choose a destination that does not exist.

```sh
mkdir -p backups
python3 -m readings_kit backup --db data/probe.sqlite3 --output backups/probe-001.sqlite3
python3 -m readings_kit restore --input backups/probe-001.sqlite3 --db data/probe-restored.sqlite3
python3 -m readings_kit serve --config my-probe.toml --db data/probe-restored.sqlite3
```

Restoration checks SQLite integrity and creates a new database. It refuses to overwrite a file. Keep the matching configuration. Stop the original instance before resuming collection on the restored database. Protect backups and keep a copy on another drive. The destination filesystem must support hard links. For a drive without hard links, create the backup locally first and copy the completed backup to the drive.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| `python3` is missing or too old | Install Python 3.11 or newer from your distribution or python.org. |
| Port already in use | Add `--port 8766` to the start command. |
| Page cannot be reached | Check the terminal and open the address on the same computer. |
| Missing or stale reading | Check the terminal, system clock and the probe’s `w1_slave` file. |
| Configuration differs | Choose a new `--db` path. Keep the old database and configuration. |
| Backup refused | Check directory permissions and choose an unused destination. |

## Security and limits

The server binds only to `127.0.0.1`. Anyone or any application with access to this computer can read the measurements. The kit has no authentication, TLS or multiuser network service. Do not expose it to the Internet. Protect the data and backup files on your system.

Automatic startup, data rotation and external alerts are outside this version. Monitor free disk space. The simulation works without hardware. The DS18B20 parser is tested with fictional files. No physical Raspberry Pi or x86 mini-PC test has been performed.

## Run tests

```sh
python3 -m unittest discover -s tests -v
```

The code and graphics were written for this kit. MIT is the proposed license. See [rights and publication](docs/rights.en.md).
