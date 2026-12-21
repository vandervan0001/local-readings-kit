"""Local, test-before-save configuration. Only verified readings enter the database."""

from copy import deepcopy
import re
from secrets import token_hex
from threading import Lock
import time
from unicodedata import normalize

from .sources import (SHELLY_UNITS, W1_ID, W1_ROOT, collect, label, number,
                      read_point, read_shelly, validate_config)
from .store import Store


def name_and_id(value, items):
    name = label(value).strip()
    if any(item["label"].casefold() == name.casefold() for item in items):
        raise ValueError("duplicate")
    ascii_name = normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    base = re.sub("[^a-z0-9]+", "-", ascii_name).strip("-")[:26] or "item"
    used = {item["id"] for item in items}
    ident = base
    index = 1
    while ident in used:
        index += 1
        ident = f"{base}-{index}"
    return {"id": ident, "label": name}


def new_metric(data, device):
    source = device["source"]
    metrics = device["metrics"]
    metric = name_and_id(data["metric"], metrics)
    if source == "shelly":
        field = data["field"]
        if any(m["field"] == field for m in metrics):
            raise ValueError("duplicate")
        metric.update(field=field, unit=SHELLY_UNITS[field])
    elif source == "w1":
        metric["unit"] = "°C"
    else:
        metric["unit"] = label(data["unit"]).strip()
        if source == "simulated":
            low, high = number(data["low"]), number(data["high"])
            if high <= low:
                raise ValueError("range")
            metric.update(low=low, high=high, period_seconds=600)
        elif source == "modbus":
            for key in ("function", "address", "kind", "factor"):
                metric[key] = data[key]
    metrics.append(metric)
    return metric


def probe_ids():
    try:
        return sorted(p.name for p in W1_ROOT.glob("28-*") if W1_ID.fullmatch(p.name))
    except OSError:
        return []


class Setup:
    def __init__(self, path):
        self.store, self.config = Store.guided(path)
        self.version = token_hex(16)
        self.passwords = {}
        self.pending = None
        self.lock = Lock()
        self.testing = Lock()

    def snapshot(self):
        with self.lock:
            return self.version, self.config, self.passwords.copy()

    def cycle(self, health, stop):
        version, config, passwords = self.snapshot()
        rows, errors = collect(config, None, passwords, stop)
        with self.lock:
            if self.pending and self.pending[0] < time.monotonic():
                self.pending = None
            if version == self.version:
                self.store.put(rows)
                health.update(int(time.time()), errors)

    def test(self, version, data):
        if not self.testing.acquire(blocking=False):
            raise ValueError("busy")
        try:
            with self.lock:
                if self.version != version:
                    raise ValueError("expired")
                self.pending = None
            return self._preview(version, data)
        finally:
            self.testing.release()

    def _preview(self, version, data):
        current, config, passwords = self.snapshot()
        if version != current:
            raise ValueError("expired")
        proposed = deepcopy(config)
        devices = proposed["devices"]
        action = data["action"]
        if action == "new":
            device = name_and_id(data["name"], devices)
            device.update(source=data["source"], metrics=[])
            devices.append(device)
        elif action in ("point", "reconnect"):
            device = next((d for d in devices if d["id"] == data["device"]), None)
            if not device:
                raise ValueError("invalid")
        else:
            raise ValueError("invalid")

        source = device["source"]
        if source != "simulated" and data.get("authorized") is not True:
            raise ValueError("permission")
        if source == "w1":
            if action != "new":
                raise ValueError("invalid")
            device["sensor_id"] = data["sensor_id"]
        if action == "reconnect" and source not in ("modbus", "shelly"):
            raise ValueError("invalid")
        if action != "point" and source in ("modbus", "shelly"):
            device.update(ip=data["ip"], port=data["port"])
            if source == "modbus" and action == "new":
                device["unit_id"] = data["unit_id"]
            if source == "shelly":
                password = data.get("password", "")
                if not isinstance(password, str) or len(password) > 256:
                    raise ValueError("auth")
                # Never reuse a password at a changed address.
                passwords[device["id"]] = password
                device["protected"] = bool(password)
        metric = device["metrics"][0] if action == "reconnect" else new_metric(data, device)
        validate_config(proposed, guided=True)
        status = None
        if source == "shelly":
            password = passwords.get(device["id"], "")
            if device["protected"] and not password:
                raise ValueError("auth")
            status = read_shelly(device["ip"], device["port"], password)
        timestamp = int(time.time())
        try:
            value = read_point(device, metric, timestamp, status)
        except (ValueError, OSError):
            if source == "w1":
                raise ValueError("probe") from None
            raise
        row = (device["id"], metric["id"], timestamp, value)
        ticket = token_hex(16)
        with self.lock:
            if self.version != version:
                raise ValueError("expired")
            self.pending = (time.monotonic() + 120, ticket, proposed, row, passwords)
        return {"ticket": ticket, "device": device["label"], "metric": metric["label"],
                "value": value, "unit": metric["unit"]}

    def save(self, version, ticket, health):
        with self.lock:
            if (self.version != version or not self.pending or ticket != self.pending[1]
                    or time.monotonic() > self.pending[0]):
                raise ValueError("expired")
            _, _, config, row, passwords = self.pending
            self.store.save_setup(config, row)
            self.config, self.passwords = config, passwords
            self.pending = None
            self.version = token_hex(16)
            errors = [s for s in health.read()["errors"] if not s.startswith(row[0] + ": ")]
            health.update(row[2], errors)
            return {"device": row[0], "metric": row[1]}
