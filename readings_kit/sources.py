"""Configuration validation and read-only measurement sources."""

import hashlib
import json
import math
from pathlib import Path
import re
import tomllib

ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,31}\Z")
W1_ID = re.compile(r"28-[0-9a-f]{12}\Z")
W1_ROOT = Path("/sys/bus/w1/devices")
W1_BYTES = r"(?:[0-9a-fA-F]{2}\s+){9}"


def keys(obj, required, optional=()):
    if not isinstance(obj, dict) or set(required) - obj.keys() or obj.keys() - set(required) - set(optional):
        raise ValueError(f"Expected fields: {', '.join(required)}")


def identifier(value):
    if not isinstance(value, str) or not ID.fullmatch(value):
        raise ValueError("Invalid ID (a-z, 0-9, _ or -, max. 32 characters)")
    return value


def number(value):
    if type(value) not in (int, float):
        raise ValueError("Expected a finite number")
    try:
        value = float(value)
    except OverflowError as exc:
        raise ValueError("Number too large") from exc
    if not math.isfinite(value):
        raise ValueError("Expected a finite number")
    return value


def label(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 100:
        raise ValueError("Invalid label")
    return value


def load_config(path):
    with Path(path).open("rb") as stream:
        config = tomllib.load(stream)
    keys(config, ("interval_seconds", "devices"))
    interval = config["interval_seconds"]
    if type(interval) is not int or not 5 <= interval <= 3600:
        raise ValueError("Interval must be between 5 and 3600 seconds")
    devices = config["devices"]
    if not isinstance(devices, list) or not 1 <= len(devices) <= 32:
        raise ValueError("Configure 1 to 32 devices")
    seen = set()
    for device in devices:
        keys(device, ("id", "label", "source", "metrics"), ("sensor_id", "label_en"))
        ident = identifier(device["id"])
        if ident in seen:
            raise ValueError("Duplicate device")
        seen.add(ident)
        label(device["label"])
        if "label_en" in device:
            label(device["label_en"])
        source = device["source"]
        if source not in ("simulated", "w1"):
            raise ValueError("Unknown source")
        if source == "w1":
            if not isinstance(device.get("sensor_id"), str) or not W1_ID.fullmatch(device["sensor_id"]):
                raise ValueError("Invalid DS18B20 ID")
        elif "sensor_id" in device:
            raise ValueError("sensor_id is reserved for w1")
        metrics = device["metrics"]
        if not isinstance(metrics, list) or not 1 <= len(metrics) <= 16:
            raise ValueError("Configure 1 to 16 measurements per device")
        if source == "w1" and len(metrics) != 1:
            raise ValueError("Only one temperature per w1 probe")
        names = set()
        for metric in metrics:
            extra = ("low", "high", "period_seconds") if source == "simulated" else ()
            keys(metric, ("id", "label", "unit") + extra, ("label_en",))
            ident = identifier(metric["id"])
            if ident in names:
                raise ValueError("Duplicate measurement")
            names.add(ident)
            label(metric["label"])
            if "label_en" in metric:
                label(metric["label_en"])
            label(metric["unit"])
            if source == "simulated":
                if number(metric["low"]) >= number(metric["high"]) or number(metric["period_seconds"]) < 5:
                    raise ValueError("Invalid simulated range or period")
            elif metric["unit"] != "°C":
                raise ValueError("The w1 probe reports degrees Celsius")
    return config


def fingerprint(config):
    # Bind the database to the complete source configuration to prevent mixing sources.
    encoded = json.dumps(config, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def simulated(metric, timestamp):
    phase = 2 * math.pi * (timestamp % metric["period_seconds"]) / metric["period_seconds"]
    middle = (metric["low"] + metric["high"]) / 2
    amplitude = (metric["high"] - metric["low"]) / 2
    return round(middle + amplitude * math.sin(phase), 3)


def read_w1(sensor_id, root=W1_ROOT):
    if not W1_ID.fullmatch(sensor_id):
        raise ValueError("Invalid DS18B20 ID")
    lines = (root / sensor_id / "w1_slave").read_text(encoding="ascii").splitlines()
    if len(lines) != 2 or not re.fullmatch(W1_BYTES + r":\s*crc=[a-fA-F0-9]{2}\s+YES\s*", lines[0]):
        raise ValueError("Invalid 1-Wire CRC")
    match = re.fullmatch(W1_BYTES + r"t=(-?\d{1,6})\s*", lines[1])
    if not match:
        raise ValueError("Missing 1-Wire temperature")
    value = int(match[1]) / 1000
    if not -55 <= value <= 125:
        raise ValueError("Temperature outside DS18B20 range")
    return value


def collect(config, timestamp):
    rows, errors = [], []
    for device in config["devices"]:
        try:
            for metric in device["metrics"]:
                value = (simulated(metric, timestamp) if device["source"] == "simulated"
                         else read_w1(device["sensor_id"]))
                rows.append((device["id"], metric["id"], timestamp, number(value)))
        except (OSError, ValueError, UnicodeError) as exc:
            errors.append(f'{device["id"]}: {exc}')
    return rows, errors
