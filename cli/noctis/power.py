"""Power supply state and change notifications, straight from the kernel (no polling)."""
import socket
from pathlib import Path

from . import paths

NETLINK_KOBJECT_UEVENT = 15


def _supplies():
    for directory in sorted(Path(paths.system("/sys/class/power_supply")).glob("*")):
        try:
            # "Device" scope is the battery of a mouse or a headset, not of the computer.
            scope = directory / "scope"
            if scope.exists() and scope.read_text().strip() == "Device":
                continue
            yield directory, (directory / "type").read_text().strip()
        except OSError:
            continue


def _value(directory, name):
    try:
        return (directory / name).read_text().strip()
    except OSError:
        return None


def battery():
    """{"percent", "status"} of the main battery, or None on a desktop or in a virtual machine."""
    for directory, kind in _supplies():
        if kind == "Battery" and _value(directory, "present") != "0":
            capacity = _value(directory, "capacity")
            return {"percent": int(capacity) if capacity and capacity.isdigit() else None, "status": _value(directory, "status")}
    return None


def on_battery():
    """True only when the machine has a battery and no charger is plugged in."""
    mains = [_value(directory, "online") for directory, kind in _supplies() if kind in ("Mains", "USB")]
    if any(value == "1" for value in mains):
        return False
    state = battery()
    return bool(state) and state["status"] in ("Discharging", "Not charging", "Unknown")


def monitor():
    """Socket that becomes readable on kernel device events, or None."""
    try:
        connection = socket.socket(socket.AF_NETLINK, socket.SOCK_RAW | socket.SOCK_CLOEXEC | socket.SOCK_NONBLOCK, NETLINK_KOBJECT_UEVENT)
        connection.bind((0, 1))
        return connection
    except OSError:
        return None


def is_power_event(message):
    return b"SUBSYSTEM=power_supply" in message
