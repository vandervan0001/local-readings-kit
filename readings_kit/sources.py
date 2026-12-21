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


def keys(obj, required, optional=()):
    if not isinstance(obj, dict) or set(required) - obj.keys() or obj.keys() - set(required) - set(optional):
        raise ValueError(f"Champs attendus : {', '.join(required)}")


def identifier(value):
    if not isinstance(value, str) or not ID.fullmatch(value):
        raise ValueError("Identifiant invalide (a-z, 0-9, _ ou -, 32 caractères max.)")
    return value


def number(value):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("Nombre fini attendu")
    return value


def label(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 100:
        raise ValueError("Libellé invalide")
    return value


def load_config(path):
    with Path(path).open("rb") as stream:
        config = tomllib.load(stream)
    keys(config, ("interval_seconds", "devices"))
    interval = config["interval_seconds"]
    if type(interval) is not int or not 5 <= interval <= 3600:
        raise ValueError("Intervalle attendu entre 5 et 3600 secondes")
    devices = config["devices"]
    if not isinstance(devices, list) or not 1 <= len(devices) <= 32:
        raise ValueError("Prévoir 1 à 32 appareils")
    seen = set()
    for device in devices:
        keys(device, ("id", "label", "source", "metrics"), ("sensor_id",))
        ident = identifier(device["id"])
        if ident in seen:
            raise ValueError("Appareil en double")
        seen.add(ident)
        label(device["label"])
        source = device["source"]
        if source not in ("simulated", "w1"):
            raise ValueError("Source inconnue")
        if source == "w1":
            if not isinstance(device.get("sensor_id"), str) or not W1_ID.fullmatch(device["sensor_id"]):
                raise ValueError("Identifiant DS18B20 invalide")
        elif "sensor_id" in device:
            raise ValueError("sensor_id réservé à w1")
        metrics = device["metrics"]
        if not isinstance(metrics, list) or not 1 <= len(metrics) <= 16:
            raise ValueError("Prévoir 1 à 16 mesures par appareil")
        if source == "w1" and len(metrics) != 1:
            raise ValueError("Une seule température par sonde w1")
        names = set()
        for metric in metrics:
            extra = ("low", "high", "period_seconds") if source == "simulated" else ()
            keys(metric, ("id", "label", "unit") + extra)
            ident = identifier(metric["id"])
            if ident in names:
                raise ValueError("Mesure en double")
            names.add(ident)
            label(metric["label"])
            label(metric["unit"])
            if source == "simulated":
                if number(metric["low"]) >= number(metric["high"]) or number(metric["period_seconds"]) < 5:
                    raise ValueError("Plage ou période simulée invalide")
            elif metric["unit"] != "°C":
                raise ValueError("La sonde w1 fournit des degrés Celsius")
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
        raise ValueError("Identifiant DS18B20 invalide")
    lines = (root / sensor_id / "w1_slave").read_text(encoding="ascii").splitlines()
    if len(lines) != 2 or not lines[0].rstrip().endswith("YES"):
        raise ValueError("CRC 1-Wire invalide")
    match = re.search(r"(?:^|\s)t=(-?\d+)\s*$", lines[1])
    if not match:
        raise ValueError("Température 1-Wire absente")
    value = int(match[1]) / 1000
    if not -55 <= value <= 125:
        raise ValueError("Température hors plage DS18B20")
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
            errors.append(f'{device["id"]} : {exc}')
    return rows, errors
