# Add your first measurement

[Français](assistant.md) · [Install the kit](../README.en.md)

A **point** is one measurement from a device, such as temperature.

## Try it without hardware

On Linux or macOS with Python 3.11 or later, open a terminal in the folder containing the README. Start the kit and leave the terminal open.

```sh
python3 -m readings_kit
```

1. Open the [dashboard in English](http://127.0.0.1:8765/?lang=en) on this computer. **New device** opens automatically the first time. On later visits, click **+ New device**.
2. Click **Simulator**, keep the name “Workshop” and click **Continue**.
3. Name the point “Temperature”. Enter `°C`, a minimum of `18` and a maximum of `24`.
4. Click **Test reading**. Check that the value is between 18 and 24 °C, then click **Save**. If more than two minutes have passed, run the test again.
5. The card shows the simulated temperature. To add humidity, click **New point**, choose “Workshop” and name the point “Humidity”. Use `%` with limits of `40` and `60`. Test and save the reading.

To stop collection, press Ctrl+C in the terminal. Run the same command from the same folder to return to your points. If the port is busy, run `python3 -m readings_kit setup --port 8766 --db data/installation.sqlite3` and open [the dashboard on port 8766](http://127.0.0.1:8766/?lang=en).

## Add a physical device

Click **New device**, choose the source and confirm that you have permission to read it. Compare the test result with the device’s own reading before saving. These steps have not been tested on physical hardware.

The kit does not scan the network or change network settings. If the device’s IP address changes, use **Reconnect**. For a different device, create a separate entry to keep the histories apart.

### DS18B20 probe on Linux

Run `ls /sys/bus/w1/devices/` in a second terminal. Use the full ID starting with `28-`. If none appears, check [probe detection](hardware.en.md) first. The [Linux driver](https://docs.kernel.org/w1/slaves/w1_therm.html) provides the temperature.

### Shelly Plus plug with power metering

Find the plug’s private IPv4 address in your router’s device list. Enter it without `http://` and keep port `80` unless configured otherwise. Choose a [measurement available on `switch:0`](https://shelly-api-docs.shelly.cloud/gen2/ComponentsAndServices/Switch/). The kit can read power (W), voltage (V), current (A) and energy (Wh).

If your Gen2 or newer plug requires a [local password](https://shelly-api-docs.shelly.cloud/gen2/General/Authentication/), use the plug’s `admin` password. The kit keeps it in memory until shutdown. After restarting, click **Reconnect**, enter it again, test and save.

### Modbus TCP meter or gateway

Find the private IPv4 address of the meter or its Modbus gateway, the port (usually `502`) and the meter’s Unit ID (1 to 247). Use the manufacturer’s register map to fill in the remaining fields.

| Field | What to look for in the manual |
| --- | --- |
| Function | `03` for holding registers or `04` for input registers |
| Address | Zero-based offset |
| Format | Unsigned `uint16`, signed `int16` or `float32` across two registers, high word first |
| Factor | Number to multiply the raw reading by |

In this fictional example, a meter reports tenths of a degree. Function `04` reads address `0` as `int16`. With a factor of `0.1`, a raw reading of `215` gives 21.5 °C.

Check how the manual numbers registers. If numbering starts at 1, the first register maps to [Modbus address](https://www.modbus.org/modbus-specifications) `0`. If the manual already lists zero-based offsets, use them as printed.

## Back up and restore your points

The SQLite backup includes settings and readings but excludes passwords. Keep it private and restore only your own backups. From the kit folder, use filenames that do not exist yet.

```sh
mkdir -p backups
python3 -m readings_kit backup --db data/installation.sqlite3 --output backups/installation-01.sqlite3
python3 -m readings_kit restore --input backups/installation-01.sqlite3 --db data/restored.sqlite3
```

Stop the original collector with Ctrl+C, then start the restored copy. Check your points and their history.

```sh
python3 -m readings_kit setup --db data/restored.sqlite3
```
