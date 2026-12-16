"""Read-only discovery of disks, operating systems and network for the install assistant.

Nothing in this module writes to a disk: file systems are mounted read-only with journal
replay disabled, and unmounted immediately.
"""
import json
import os
import re
import subprocess
import tempfile
from contextlib import contextmanager

MIN_INSTALL_BYTES = 40 * 1024 ** 3
INSTALL_MEDIA_MOUNTS = ("/run/install/repo", "/run/install/isodir", "/run/initramfs/live")
INSTALL_MEDIA_LABELS = ("NOCTIS-45", "NOCTIS_REPO", "NOCTIS-ANS")
RO_OPTIONS = {
    "ext2": "ro", "ext3": "ro,noload", "ext4": "ro,noload", "xfs": "ro,norecovery",
    "btrfs": "ro,rescue=nologreplay", "vfat": "ro", "ntfs": "ro", "exfat": "ro",
}


def run(*cmd, timeout=30):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, errors="replace")
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, str(e)
    return p.returncode, p.stdout


def human(size):
    size = float(size)
    for unit in ("o", "Kio", "Mio", "Gio", "Tio"):
        if size < 1024 or unit == "Tio":
            return f"{size:.0f} {unit}" if size >= 100 or unit == "o" else f"{size:.1f} {unit}"
        size /= 1024


def lsblk():
    rc, out = run("lsblk", "-J", "-b", "-o",
                  "NAME,KNAME,PATH,TYPE,SIZE,MODEL,SERIAL,WWN,TRAN,RM,RO,PTTYPE,FSTYPE,LABEL,"
                  "PARTLABEL,PARTTYPE,UUID,MOUNTPOINTS,PKNAME")
    if rc:
        raise RuntimeError("lsblk failed: " + out)
    return json.loads(out)["blockdevices"]


def walk(device):
    yield device
    for child in device.get("children") or []:
        yield from walk(child)


def is_install_media(disk):
    for dev in walk(disk):
        mounts = [m for m in (dev.get("mountpoints") or []) if m]
        if any(m.startswith(INSTALL_MEDIA_MOUNTS) for m in mounts):
            return True
        if dev.get("label") in INSTALL_MEDIA_LABELS or dev.get("fstype") == "iso9660":
            return True
    return False


def in_use(disk):
    return any(m for dev in walk(disk) for m in (dev.get("mountpoints") or []))


@contextmanager
def mounted(path, fstype):
    target = tempfile.mkdtemp(prefix="noctis-ro-")
    options = RO_OPTIONS.get(fstype)
    ok = False
    if options:
        for driver in (("ntfs3", "ntfs-3g") if fstype == "ntfs" else (fstype,)):
            if run("mount", "-t", driver, "-o", options, path, target)[0] == 0:
                ok = True
                break
    try:
        yield target if ok else None
    finally:
        if ok:
            run("umount", target)
        os.rmdir(target)


def ci_path(root, *parts):
    """Resolve a path case-insensitively (NTFS and FAT)."""
    current = root
    for part in parts:
        try:
            match = next(e for e in os.listdir(current) if e.lower() == part.lower())
        except (OSError, StopIteration):
            return None
        current = os.path.join(current, match)
    return current


def hibernation_state(root):
    """Return True when hiberfil.sys holds an image (hibernation or Fast Startup)."""
    path = ci_path(root, "hiberfil.sys")
    if not path:
        return False
    try:
        with open(path, "rb") as f:
            return f.read(4).lower() in (b"hibr", b"rstr")
    except OSError:
        return None


def os_release(root):
    for prefix in ("", "root", "@", "@rootfs"):
        for rel in ("etc/os-release", "usr/lib/os-release"):
            path = os.path.join(root, prefix, rel)
            if os.path.isfile(path):
                with open(path, encoding="utf-8", errors="replace") as f:
                    m = re.search(r'^PRETTY_NAME="?([^"\n]+)', f.read(), re.M)
                return m.group(1) if m else "Linux"
    return None


def inspect_partition(part):
    """Describe one partition: {"role", "os", "bitlocker", "hibernated", "efi_dirs"}."""
    fstype = (part.get("fstype") or "").lower()
    info = {"path": part["path"], "name": part["name"], "size": part["size"], "fstype": part.get("fstype"),
            "label": part.get("label") or part.get("partlabel"), "role": None, "os": None,
            "bitlocker": fstype == "bitlocker", "hibernated": False, "efi_dirs": []}
    parttype = (part.get("parttype") or "").lower()
    if parttype == "c12a7328-f81f-11d2-ba4b-00a0c93ec93b" or parttype == "0xef":
        info["role"] = "esp"
    elif parttype == "de94bba4-06d1-4d40-a16a-bfd50179d6ac" or parttype == "0x27":
        info["role"] = "recovery"
    elif parttype == "e3c9e316-0b5c-4db8-817d-f92df00215ae":
        info["role"] = "msr"
    elif fstype == "crypto_luks":
        info["role"] = "encrypted"
    if info["bitlocker"]:
        info["os"] = "Windows (BitLocker)"
    if fstype in RO_OPTIONS and info["role"] != "msr":
        with mounted(part["path"], fstype) as root:
            if root and info["role"] == "esp":
                efi = ci_path(root, "EFI")
                info["efi_dirs"] = sorted(os.listdir(efi)) if efi else []
            elif root and fstype == "ntfs":
                if ci_path(root, "Windows", "System32", "ntoskrnl.exe"):
                    info["os"] = "Windows"
                info["hibernated"] = hibernation_state(root)
            elif root:
                info["os"] = os_release(root)
    return info


def parse_free_regions(text):
    """Parse `parted -m unit B print free`, keeping unallocated regions above 1 MiB."""
    regions = []
    for line in text.splitlines():
        fields = line.rstrip(";").split(":")
        if len(fields) >= 5 and fields[4] == "free" and fields[0] == "1":
            start, end, size = (int(f.rstrip("B")) for f in fields[1:4])
            if size > 1024 ** 2:
                regions.append({"start": start, "end": end, "size": size})
    return sorted(regions, key=lambda r: -r["size"])


def free_regions(path):
    rc, out = run("parted", "-s", "-m", path, "unit", "B", "print", "free")
    return parse_free_regions(out) if rc == 0 else []


def describe_disk(disk):
    parts = [p for p in walk(disk) if p["type"] == "part"]
    details = [inspect_partition(p) for p in parts]
    return {
        "name": disk["name"], "path": disk["path"], "size": disk["size"],
        "model": (disk.get("model") or "disque sans nom").strip(),
        "serial": (disk.get("serial") or disk.get("wwn") or "").strip(),
        "transport": disk.get("tran") or "", "removable": bool(disk.get("rm")) or disk.get("tran") == "usb",
        "table": disk.get("pttype"), "partitions": details,
        "free": free_regions(disk["path"]) if disk.get("pttype") else
                [{"start": 0, "end": disk["size"], "size": disk["size"]}],
        "systems": [p["os"] for p in details if p["os"]],
        "too_small": disk["size"] < MIN_INSTALL_BYTES,
    }


def disks():
    """Disks on which installing is possible. The install medium is never listed."""
    result = []
    for dev in lsblk():
        if dev["type"] != "disk" or dev.get("ro") or not dev["size"]:
            continue
        if re.match(r"(zram|ram|loop|sr|fd|nbd)", dev["name"]):
            continue
        if is_install_media(dev) or in_use(dev):
            continue
        result.append(describe_disk(dev))
    return result


def is_uefi():
    return os.path.isdir("/sys/firmware/efi")


def secure_boot(folder="/sys/firmware/efi/efivars"):
    """True or False, None when the firmware state cannot be read."""
    try:
        name = next(n for n in os.listdir(folder) if n.startswith("SecureBoot-"))
        with open(os.path.join(folder, name), "rb") as f:
            return f.read()[4] == 1
    except (OSError, IndexError, StopIteration):
        return None


def dual_boot_report(disk):
    """What the user must know before installing next to the systems of this disk."""
    blockers, warnings = [], []
    parts = disk["partitions"]
    largest = disk["free"][0]["size"] if disk["free"] else 0
    if largest < MIN_INSTALL_BYTES:
        blockers.append("space")
    if is_uefi() and disk["table"] not in ("gpt", None):
        blockers.append("mbr-uefi")
    if not is_uefi() and disk["table"] == "gpt" and any("Windows" in s for s in disk["systems"]):
        blockers.append("bios-gpt")
    if any(p["bitlocker"] for p in parts):
        warnings.append("bitlocker")
    if any(p["hibernated"] for p in parts):
        warnings.append("hibernated")
    if any(p["hibernated"] is None for p in parts):
        warnings.append("hibernation-unknown")
    if any(p["role"] == "recovery" for p in parts):
        warnings.append("recovery")
    return blockers, warnings, largest


def online(timeout=12):
    """True when the Fedora mirror list answers over HTTPS."""
    url = "https://mirrors.fedoraproject.org/metalink?repo=fedora-45&arch=x86_64"
    return run("curl", "-fsS", "-o", "/dev/null", "--max-time", str(timeout), url, timeout=timeout + 5)[0] == 0


def wifi_networks():
    rc, out = run("nmcli", "-t", "-e", "yes", "-f", "SSID,SIGNAL,SECURITY", "device", "wifi", "list",
                  "--rescan", "yes", timeout=40)
    networks, seen = [], set()
    for line in out.splitlines() if rc == 0 else []:
        fields = [f.replace("\\:", ":").replace("\\\\", "\\") for f in re.split(r"(?<!\\):", line)]
        if len(fields) >= 3 and fields[0] and fields[0] not in seen:
            seen.add(fields[0])
            networks.append({"ssid": fields[0], "signal": fields[1], "security": fields[2] or "ouvert"})
    return networks


def wifi_connect(ssid, password):
    """Connect without exposing the password on a command line."""
    cmd = ["nmcli", "--ask", "device", "wifi", "connect", ssid]
    try:
        p = subprocess.run(cmd, input=(password or "") + "\n", capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, str(e)
    return p.returncode == 0, (p.stdout + p.stderr).strip()
