"""Read meter values from one explicitly configured Shelly Gen2+ switch."""

from contextlib import closing
from hashlib import sha256
from http.client import HTTPConnection, HTTPException
from ipaddress import IPv4Address, IPv4Network
import json
import math
import re
import secrets
from urllib.request import parse_http_list

_PRIVATE = tuple(IPv4Network(net) for net in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))
_PATH = "/rpc/Shelly.GetStatus"
_MAX_BYTES = 128 * 1024


def validate_endpoint(ip, port):
    if not isinstance(ip, str) or type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("unreachable")
    try:
        address = IPv4Address(ip)
    except ValueError:
        raise ValueError("unreachable") from None
    if not any(address in network for network in _PRIVATE):
        raise ValueError("unreachable")


def _digest(challenge, password):
    # Shelly HTTP uses the actual method and URI, unlike the WebSocket RPC variant.
    scheme, _, params = challenge.partition(" ")
    if scheme.lower() != "digest" or not isinstance(password, str) or not password:
        raise ValueError("auth")
    fields = {}
    for part in parse_http_list(params):
        key, equals, value = part.partition("=")
        key = key.strip().lower()
        value = value.strip()
        if not equals or key in fields:
            raise ValueError("auth")
        if value.startswith('"') and value.endswith('"'):
            value = value[1:-1]
        fields[key] = value
    realm, nonce = fields.get("realm", ""), fields.get("nonce", "")
    qop = {item.strip().lower() for item in fields.get("qop", "").split(",")}
    if fields.get("algorithm", "").upper() != "SHA-256" or "auth" not in qop:
        raise ValueError("auth")
    # Only reflect safe ASCII challenge values in quoted HTTP fields.
    reflected = [realm, nonce]
    if "opaque" in fields:
        reflected.append(fields["opaque"])
    for value in reflected:
        if not re.fullmatch(r'[ -~]{1,512}', value) or '"' in value or "\\" in value:
            raise ValueError("auth")
    cnonce = secrets.randbelow(2**31 - 1) + 1
    try:
        ha1 = sha256(f"admin:{realm}:{password}".encode()).hexdigest()
    except UnicodeEncodeError:
        raise ValueError("auth") from None
    ha2 = sha256(f"GET:{_PATH}".encode()).hexdigest()
    response = sha256(f"{ha1}:{nonce}:00000001:{cnonce}:auth:{ha2}".encode()).hexdigest()
    header = (f'Digest username="admin", realm="{realm}", nonce="{nonce}", uri="{_PATH}", '
              f'algorithm=SHA-256, qop=auth, nc=00000001, cnonce="{cnonce}", response="{response}"')
    if "opaque" in fields:
        header += f', opaque="{fields["opaque"]}"'
    return header


def _get(ip, port, headers):
    # HTTPConnection connects directly. It does not follow redirects or use a proxy.
    try:
        with closing(HTTPConnection(ip, port, timeout=3)) as connection:
            connection.request("GET", _PATH, headers=headers)
            with connection.getresponse() as response:
                if response.status == 401:
                    return response.getheader("WWW-Authenticate", ""), None
                if response.status == 403:
                    raise ValueError("auth")
                if response.status != 200:
                    raise ValueError("response")
                length = response.length
                if length is not None and length > _MAX_BYTES:
                    raise ValueError("response")
                body = response.read(_MAX_BYTES + 1)
                if len(body) > _MAX_BYTES or (length is not None and length != len(body)):
                    raise ValueError("response")
                return None, body
    except OSError:
        raise ValueError("unreachable") from None
    except HTTPException:
        raise ValueError("response") from None


def _measurements(body):
    try:
        status = json.loads(body.decode("utf-8"))
    except (ValueError, RecursionError):
        raise ValueError("response") from None
    switch = status.get("switch:0") if isinstance(status, dict) else None
    if not isinstance(switch, dict):
        raise ValueError("response")
    values = {name: switch.get(name) for name in ("apower", "voltage", "current")}
    energy = switch.get("aenergy")
    if isinstance(energy, dict):
        values["energy"] = energy.get("total")  # Wh
    result = {}
    for name, value in values.items():
        if type(value) in (int, float):
            try:
                if math.isfinite(value):
                    result[name] = float(value)
            except OverflowError:
                continue
    if not result:
        raise ValueError("response")
    return result


def read_shelly(ip, port=80, password=""):
    """Fetch switch:0 once, with at most one SHA-256 Digest challenge response."""
    validate_endpoint(ip, port)
    challenge, body = _get(ip, port, {})
    if challenge is not None:
        auth = _digest(challenge, password)
        challenge, body = _get(ip, port, {"Authorization": auth})
        if challenge is not None:
            raise ValueError("auth")
    return _measurements(body)
