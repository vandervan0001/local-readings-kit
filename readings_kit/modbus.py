"""One read-only Modbus TCP request to an explicitly configured IPv4 endpoint."""

from ipaddress import IPv4Address, IPv4Network
import math
from socket import AF_INET, SOCK_STREAM, socket
import struct
from time import monotonic


_NETWORKS = tuple(IPv4Network(net) for net in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))
_FORMATS = {"uint16": ">H", "int16": ">h", "float32": ">f"}
_TIMEOUT = 2.0


def validate_register(ip, port=502, unit_id=None, function=None, address=None, kind=None, factor=1):
    """Validate locally. Never infer a register, function or device address."""
    try:
        if type(ip) is not str:
            raise ValueError
        target = IPv4Address(ip)
        if not any(target in network for network in _NETWORKS):
            raise ValueError
        if type(port) is not int or not 1 <= port <= 65535:
            raise ValueError
        if type(unit_id) is not int or not 1 <= unit_id <= 247:
            raise ValueError
        if type(function) is not int or function not in (3, 4):
            raise ValueError
        if type(kind) is not str or kind not in _FORMATS:
            raise ValueError
        if type(address) is not int or not 0 <= address <= (65534 if kind == "float32" else 65535):
            raise ValueError
        if type(factor) not in (int, float) or not math.isfinite(factor) or factor == 0:
            raise ValueError
    except (ValueError, OverflowError):
        raise ValueError("register") from None


def _remaining(deadline):
    remaining = deadline - monotonic()
    if remaining <= 0:
        raise TimeoutError
    return remaining


def _receive(connection, size, deadline):
    data = bytearray()
    while len(data) < size:
        connection.settimeout(_remaining(deadline))
        chunk = connection.recv(size - len(data))
        if not chunk:
            raise ValueError("response")
        data.extend(chunk)
    return data


def read_register(ip, port=502, unit_id=None, function=None, address=None, kind=None, factor=1):
    """Read one scalar. A float uses the high register first, then the low register."""
    validate_register(ip, port, unit_id, function, address, kind, factor)
    size = struct.calcsize(_FORMATS[kind])
    # A new socket carries exactly one outstanding transaction. MBAP length includes the unit ID.
    transaction = 1
    request = struct.pack(">HHHBBHH", transaction, 0, 6, unit_id, function, address, size // 2)
    deadline = monotonic() + _TIMEOUT
    try:
        with socket(AF_INET, SOCK_STREAM) as connection:
            connection.settimeout(_remaining(deadline))
            connection.connect((ip, port))
            connection.settimeout(_remaining(deadline))
            connection.sendall(request)
            header = _receive(connection, 7, deadline)
            tx, protocol, length, unit = struct.unpack(">HHHB", header)
            if (tx, protocol, unit) != (transaction, 0, unit_id) or length not in (3, size + 3):
                raise ValueError("response")
            pdu = _receive(connection, length - 1, deadline)
    except OSError:
        raise ValueError("unreachable") from None

    if length == 3:
        if pdu[0] == (function | 0x80) and pdu[1] in (1, 2, 3, 4, 5, 6, 8, 10, 11):
            raise ValueError("register")
        raise ValueError("response")
    if pdu[0] != function or pdu[1] != size:
        raise ValueError("response")
    value = struct.unpack_from(_FORMATS[kind], pdu, 2)[0] * float(factor)
    if not math.isfinite(value):
        raise ValueError("response")
    return value
