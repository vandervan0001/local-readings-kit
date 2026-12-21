# Local Readings Kit

[Guide en français](README.md)

Build a dashboard for temperature, humidity or power consumption in your browser. Readings stay in a SQLite database on the machine running the kit. On your computer, you can get started without hardware, an account or extra Python packages.

## Install without a terminal

Download the [installer for your system](https://github.com/vandervan0001/local-readings-kit/releases/latest) and double-click it. The **Source code** files are for manual setup.

- **Windows x64** · open the file ending in `windows-x64-setup.exe` and choose your language. It includes Python. Windows may block the unsigned installer.
- **Debian or Ubuntu desktop** · open the `.deb` file and click **Install**. Your package manager installs Python and any missing components.
- **Mac with Apple silicon** · Apple notarization is pending. The Mac installer is not available for download yet.

Open **Local Readings Kit**. Your browser opens the wizard. Choose **Simulator**, then **Continue**, **Test reading** and **Save**. Keep the small app window open to collect readings.

[Installation guide](docs/install.md) · [Tested compatibility](docs/install.md#tested-compatibility) · [Release history](CHANGELOG.md)

## Install on a Linux VPS

Run the guided installer over SSH. Choose a data directory, create your web account and open the dashboard in a browser. The server keeps collecting after you close the browser. [Linux server guide](docs/server.md).

## Manual setup from source

On Linux or macOS, use Python 3.11 or newer with SQLite.

On Debian or Ubuntu, `sudo apt install git python3` installs the prerequisites. On macOS, get Python from [python.org](https://www.python.org/downloads/) if needed.

[Download the ZIP](https://github.com/vandervan0001/local-readings-kit/archive/refs/heads/main.zip), extract it and open a terminal in the folder containing this README. If you have Git, you can also clone the repository.

```sh
git clone https://github.com/vandervan0001/local-readings-kit.git
cd local-readings-kit
```

## Create your first point

Run `sh start.command` in the terminal. On macOS, you can also double-click `start.command` if your system allows it. Keep the terminal open while the kit collects readings.

To start the wizard directly with Python, use these commands.

```sh
python3 --version
python3 -m readings_kit setup --open
```

Choose **English** at the top or open the [English dashboard](http://127.0.0.1:8765/?lang=en) on the same computer.

1. Choose **Simulator**, keep the name “Workshop” and click **Continue**.
2. Keep “Temperature” and the suggested values. Click **Test reading**, then **Save**.
3. Your first card appears. Click **+ New point** to add humidity or **+ New device** to connect another device.

![Choosing a source in the setup wizard](docs/setup-en.png)

The [step-by-step guide](docs/setup.md) covers connecting a device, adding points and restoring your installation. The wizard supports a DS18B20 probe on Linux, a Shelly Plus plug with power metering or a meter via Modbus TCP. Only read devices you have permission to access.

Settings and readings live in `data/installation.sqlite3`. Press Ctrl+C to stop and run the same command to reopen your dashboard. The kit keeps the optional plug password in memory. Select **Reconnect** to enter it again after each restart.

## Try a demo with six hours of history

Stop the wizard with Ctrl+C if it is using the same port. This demo uses a separate database, `data/demo.sqlite3`.

```sh
python3 -m readings_kit demo
```

Open [http://127.0.0.1:8765/?lang=en](http://127.0.0.1:8765/?lang=en) on the same computer. You should see three cards and six hours of simulated readings. New values arrive every 30 seconds. Keep the terminal open. Press Ctrl+C to stop collection.

![Three simulated values and six hours of temperature readings](docs/demo-en.png)

If the port is busy, try port 8766 and open the address printed in the terminal.

```sh
python3 -m readings_kit demo --port 8766 --db data/another-demo.sqlite3
```

The language selector at the top of the page switches between English and French.

## Use the dashboard

Each card shows the source, latest value and timestamp. **Missing** means no reading has arrived yet. **Stale** means more than three intervals have passed without a new reading. **Offline** means the browser can no longer verify the readings. It retries every ten seconds.

Select a device, measurement and period of up to 31 days. The chart averages readings when needed. Expand the table to inspect the displayed points. **Export CSV** downloads the raw readings from the start time up to, but excluding, the end time. The browser displays local times. The CSV includes UTC timestamps, source (`simulated`, `w1`, `shelly` or `modbus`) and unit.

## Optional manual setup with a TOML file

Stop the demo. Copy its configuration, then open `my-device.toml` in a text editor before starting `serve`. To simulate another room, change `label`, `label_en` and the temperature limits `low` and `high`. Set `interval_seconds` to the delay between collections, from 5 to 3,600 seconds. IDs start with a lowercase letter or digit. They can also contain hyphens and underscores after the first character, up to 32 characters total.

```sh
cp readings_kit/demo.toml my-device.toml
# Edit and save my-device.toml.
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

For points created in the browser, follow the [wizard backup instructions](docs/setup.md). The examples below cover the demo and manual setup.

You can back up the database during collection from a second terminal in the same folder. Try it with the demo first. Choose a new filename for each destination.

```sh
mkdir -p backups data
python3 -m readings_kit backup --db data/demo.sqlite3 --output backups/demo-001.sqlite3
python3 -m readings_kit restore --input backups/demo-001.sqlite3 --db data/restored-demo.sqlite3
python3 -m readings_kit demo --db data/restored-demo.sqlite3 --port 8766
```

Open [the restored copy](http://127.0.0.1:8766/?lang=en) and check that the chart contains earlier readings. The demo will add new points. Press Ctrl+C to stop it.

For a probe, back up `data/probe.sqlite3` and keep `my-probe.toml` too. Restore to a new file and stop the old instance before resuming collection.

```sh
python3 -m readings_kit backup --db data/probe.sqlite3 --output backups/probe-001.sqlite3
python3 -m readings_kit restore --input backups/probe-001.sqlite3 --db data/probe-restored.sqlite3
python3 -m readings_kit serve --config my-probe.toml --db data/probe-restored.sqlite3
```

Both commands check SQLite integrity and refuse to overwrite a file. Create the backup on a filesystem that supports hard links. Copy the completed file and its configuration to another protected drive.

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

The dashboard binds only to `127.0.0.1`. Anyone with access to this computer can view readings and configure points. The dashboard has no password. Keep it off the Internet. Protect the database and backup files. Only restore your own backups because collection resumes at the saved addresses.

Use network devices on a trusted private network. Measurements travel unencrypted. The kit reads Shelly channel `switch:0` over HTTP and Modbus TCP registers with functions 03 or 04. Tests use simulated replies.

Automatic startup, data rotation and external alerts are outside this version. Monitor free disk space. The simulation works without hardware. The DS18B20 parser is tested with fictional files. No physical Raspberry Pi or x86 mini-PC test has been performed.

## Run tests

```sh
python3 -m unittest discover -s tests -v
```

[Browser tests](KB.md#browser-tests) are optional. The kit is published under the [MIT license](LICENSE). See [rights and dependencies](docs/rights.en.md).
