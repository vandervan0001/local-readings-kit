# DS18B20 probe on Linux

This path uses the Linux `w1_therm` driver and its `w1_slave` file. The software checks the CRC before saving a temperature. Python performs no bus writes. The driver starts a conversion when the file is read.

## Raspberry Pi with GPIO

Suggested bench equipment

- Raspberry Pi 4 Model B, suitable power supply and Raspberry Pi OS with Python 3.11 or newer.
- DS18B20 in a TO-92 package, 4.7 kΩ resistor, wires and breadboard.

Power off and unplug the Pi before wiring. Check the package pinout in the manufacturer’s datasheet. Wire colours on assembled probes can vary.

| DS18B20 TO-92 | Raspberry Pi 4 |
| --- | --- |
| 1, GND | Physical pin 6, GND |
| 2, DQ | Physical pin 7, GPIO4 |
| 3, VDD | Physical pin 1, 3.3 V |

Place the 4.7 kΩ resistor between DQ and 3.3 V. Never apply 5 V to a GPIO. Use three-wire power with VDD connected.

After powering on, run `sudo raspi-config`, enable 1-Wire under the interface options and reboot when requested. This wiring assumes the default GPIO4. Check for the probe

```sh
ls /sys/bus/w1/devices/
```

Find the directory beginning with `28-`. Put its full name in `sensor_id` in your copy of `examples/w1.toml`. Check the reading, replacing the example ID

```sh
cat /sys/bus/w1/devices/28-000000000000/w1_slave
```

The first line should end in `YES`. The second contains `t=` followed by the temperature in thousandths of a degree Celsius. Run `collect` and then `serve` as shown in the README. If access is denied, check file permissions with your administrator. Avoid running the web server as root.

## x86 mini-PC

An ordinary Linux mini-PC usually has no Pi GPIO header. The DS9490R is a USB-to-1-Wire adapter documented by Analog Devices and the Linux `ds2490` driver. Use a compatible probe and cable. Check the cable’s RJ11 pinout with its manufacturer. Never plug it into an Ethernet port.

If your distribution provides `ds2490` and `w1_therm`, check whether the probe appears in the same sysfs directory. The kit configuration is then the same. This combination still needs qualification on the chosen hardware.

## References and evidence

- [DS18B20 datasheet](https://www.analog.com/media/en/technical-documentation/data-sheets/ds18b20.pdf)
- [4.7 kΩ pull-up resistor](https://support.analog.com/en-US/knowledgebase/article/000094969)
- [Raspberry Pi 4 datasheet](https://pip-assets.raspberrypi.com/categories/545-raspberry-pi-4-model-b/documents/RP-008341-DS-1-raspberry-pi-4-datasheet.pdf)
- [Pi 1-Wire configuration](https://www.raspberrypi.com/documentation/computers/configuration.html)
- [Linux w1_therm driver](https://docs.kernel.org/w1/slaves/w1_therm.html)
- [DS9490R adapter](https://www.analog.com/en/products/DS9490R.html) and [Linux ds2490 driver](https://docs.kernel.org/5.16/w1/masters/ds2490.html)

The parser was tested with fictional files. No physical wiring or board test has been performed. Cable length and interference can affect readings. Start with a short cable on the bench.
