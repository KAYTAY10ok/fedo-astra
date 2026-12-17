#!/usr/bin/env python3
"""Drive QEMU virtual machines for the Noctis tests (screenshots, keyboard, power).

vm.py start NAME [--iso F] [--disk F[:SIZE]]... [--firmware uefi|secureboot|bios] [--mem MiB] [--cpus N]
                 [--net user|none] [--boot cdrom|disk] [--iso-as usb|cdrom] [--gl] [--append TEXT] [--ssh PORT]
                 [--tests DIR] [--results FILE]   DIR becomes a read-only disk labelled NOCTISTEST; FILE is a raw
                 64 MiB disk (serial "results") that the guest writes a tar archive to
vm.py shot NAME FILE.png          vm.py type NAME TEXT [--layout us|ch-fr]
vm.py key NAME KEY[+KEY]...       vm.py read NAME                vm.py status|stop|kill|reset NAME
vm.py run NAME COMMAND|- [--user U] [--timeout S]  runs it in the guest once guest/agent.py is started there
vm.py wait NAME TEXT [--timeout S] [--shot FILE]   waits until TEXT is readable on the screen (tesseract)
State lives in /var/tmp/noctis/vm/NAME.
"""
import argparse
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import time

ROOT = "/var/tmp/noctis/vm"
OVMF = "/usr/share/edk2/ovmf"
SHIFT = {"!": "1", "@": "2", "#": "3", "$": "4", "%": "5", "^": "6", "&": "7", "*": "8", "(": "9", ")": "0",
         "_": "minus", "+": "equal", ":": "semicolon", '"': "apostrophe", "<": "comma", ">": "dot", "?": "slash",
         "|": "backslash", "~": "grave_accent", "{": "bracket_left", "}": "bracket_right"}
PLAIN = {" ": "spc", "-": "minus", "=": "equal", ";": "semicolon", "'": "apostrophe", ",": "comma", ".": "dot",
         "/": "slash", "\\": "backslash", "`": "grave_accent", "[": "bracket_left", "]": "bracket_right",
         "\n": "ret", "\t": "tab"}
# Physical keys (US names) that produce a character with the Swiss French layout.
CH_FR = {"y": ["z"], "z": ["y"], "Y": ["shift", "z"], "Z": ["shift", "y"], "-": ["slash"], "_": ["shift", "slash"],
         "/": ["shift", "7"], ":": ["shift", "dot"], ";": ["shift", "comma"], "=": ["shift", "0"],
         "'": ["minus"], '"': ["shift", "2"], "+": ["shift", "1"], "(": ["shift", "8"], ")": ["shift", "9"],
         "&": ["shift", "6"], "*": ["shift", "3"], "?": ["shift", "minus"], "$": ["backslash"],
         "|": ["alt_r", "7"], "@": ["alt_r", "2"], "#": ["alt_r", "3"], ">": ["shift", "less"], "<": ["less"]}


def folder(name):
    return os.path.join(ROOT, name)


class Qmp:
    def __init__(self, name):
        self.s = socket.socket(socket.AF_UNIX)
        self.s.settimeout(30)
        self.s.connect(os.path.join(folder(name), "qmp.sock"))
        self.f = self.s.makefile("rw")
        self.f.readline()
        self.cmd("qmp_capabilities")

    def cmd(self, execute, **arguments):
        self.f.write(json.dumps({"execute": execute, "arguments": arguments}) + "\n")
        self.f.flush()
        while True:
            answer = json.loads(self.f.readline())
            if "return" in answer:
                return answer["return"]
            if "error" in answer:
                raise RuntimeError(answer["error"]["desc"])

    def press(self, keys):
        self.cmd("send-key", keys=[{"type": "qcode", "data": k} for k in keys], **{"hold-time": 40})
        time.sleep(0.07)


def keys_for(char, layout):
    if layout == "ch-fr" and char in CH_FR:
        return CH_FR[char]
    if char.isalpha() and char.isascii():
        return ["shift", char.lower()] if char.isupper() else [char]
    if char.isdigit():
        return [char]
    if char in PLAIN:
        return [PLAIN[char]]
    if char in SHIFT:
        return ["shift", SHIFT[char]]
    raise SystemExit(f"cannot type {char!r} with layout {layout}")


def start(a):
    d = folder(a.name)
    os.makedirs(d, exist_ok=True)
    for f in ("qmp.sock", "serial.log"):
        if os.path.exists(os.path.join(d, f)):
            os.unlink(os.path.join(d, f))
    cmd = ["qemu-system-x86_64" if shutil.which("qemu-system-x86_64") else "qemu-kvm", "-name", a.name,
           "-enable-kvm", "-cpu", "host", "-smp", str(a.cpus), "-m", str(a.mem), "-nodefaults",
           "-qmp", f"unix:{d}/qmp.sock,server=on,wait=off", "-serial", f"file:{d}/serial.log",
           "-display", "egl-headless" if a.gl else "none",
           "-device", "virtio-vga-gl" if a.gl else "virtio-vga,xres=1920,yres=1080",
           "-device", "qemu-xhci,id=xhci", "-device", "usb-kbd,bus=xhci.0", "-device", "usb-tablet,bus=xhci.0",
           "-audiodev", "none,id=snd", "-device", "ich9-intel-hda", "-device", "hda-duplex,audiodev=snd",
           "-device", "virtio-rng-pci", "-pidfile", f"{d}/pid", "-daemonize"]
    if a.firmware == "bios":
        cmd += ["-machine", "q35"]
    else:
        secure = a.firmware == "secureboot"
        code = f"{OVMF}/OVMF_CODE_4M{'.secboot' if secure else ''}.qcow2"
        source = f"{OVMF}/OVMF_VARS_4M{'.secboot' if secure else ''}.qcow2"
        nvram = f"{d}/vars-{a.firmware}.qcow2"
        if not os.path.exists(nvram):
            shutil.copy(source, nvram)
        cmd += ["-machine", "q35" + (",smm=on" if secure else ""),
                "-drive", f"if=pflash,format=qcow2,unit=0,readonly=on,file={code}",
                "-drive", f"if=pflash,format=qcow2,unit=1,file={nvram}"]
        if secure:
            cmd += ["-global", "driver=cfi.pflash01,property=secure,value=on"]
    index = 1
    for spec in a.disk or []:
        path, _, size = spec.partition(":")
        if not os.path.exists(path):
            subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", path, size or "60G"], check=True)
        cmd += ["-drive", f"if=none,id=d{index},file={path},format=qcow2,discard=unmap,detect-zeroes=unmap,cache=unsafe",
                "-device", f"nvme,drive=d{index},serial=NOCTISTEST{index}"
                           + (f",bootindex={1 if a.boot == 'disk' else 5 + index}")]
        index += 1
    if a.iso:
        if a.iso_as == "usb":
            cmd += ["-drive", f"if=none,id=key,file={a.iso},format=raw,readonly=on",
                    "-device", f"usb-storage,bus=xhci.0,drive=key,removable=on,bootindex={2 if a.boot == 'disk' else 1}"]
        else:
            cmd += ["-drive", f"if=none,id=cd,file={a.iso},format=raw,readonly=on,media=cdrom",
                    "-device", "ahci,id=ahci", "-device", f"ide-cd,bus=ahci.0,drive=cd,bootindex={2 if a.boot == 'disk' else 1}"]
    for image in a.extra or []:
        cmd += ["-drive", f"if=none,id=x{index},file={image},format=raw,readonly=on", "-device", f"virtio-blk-pci,drive=x{index}"]
        index += 1
    if a.tests:
        image = f"{d}/tests.iso"
        subprocess.run(["xorriso", "-as", "mkisofs", "-quiet", "-V", "NOCTISTEST", "-J", "-r", "-o", image, a.tests],
                       check=True)
        cmd += ["-drive", f"if=none,id=tests,file={image},format=raw,readonly=on",
                "-device", "virtio-blk-pci,drive=tests,serial=tests"]
    if a.results:
        with open(a.results, "wb") as f:
            f.truncate(64 * 1024 ** 2)
        cmd += ["-drive", f"if=none,id=results,file={a.results},format=raw,cache=unsafe",
                "-device", "virtio-blk-pci,drive=results,serial=results"]
    cmd += ["-device", "virtio-serial-pci", "-chardev", f"socket,id=cmd,path={d}/cmd.sock,server=on,wait=off",
            "-device", "virtserialport,chardev=cmd,name=noctis.cmd"]
    if a.poweroff_on_reboot:
        cmd += ["-action", "reboot=shutdown"]
    if a.net == "user":
        forward = f",hostfwd=tcp:127.0.0.1:{a.ssh}-:22" if a.ssh else ""
        cmd += ["-netdev", "user,id=n0" + forward, "-device", "virtio-net-pci,netdev=n0"]
    if a.kernel:
        cmd += ["-kernel", a.kernel, "-initrd", a.initrd, "-append", a.append or ""]
    with open(f"{d}/command.txt", "w") as f:
        f.write(" ".join(cmd) + "\n")
    subprocess.run(cmd, check=True)
    print("started", a.name)


def screen_text(name, keep=None):
    """Text readable on the screen; dark screens are inverted and enlarged because tesseract expects print."""
    raw = os.path.join(folder(name), "ocr.png")
    big = os.path.join(folder(name), "ocr-big.png")
    Qmp(name).cmd("screendump", filename=raw, format="png")
    time.sleep(0.4)
    if keep:
        shutil.copy(raw, keep)
    subprocess.run(["magick", raw, "-colorspace", "Gray", "-negate", "-resize", "200%", big], check=True)
    out = subprocess.run(["tesseract", big, "-", "-l", "fra+eng", "--psm", "11"], capture_output=True, text=True)
    return out.stdout


def flat(text):
    return "".join(c for c in text.lower() if c.isalnum())


def wait(a):
    deadline = time.time() + a.timeout
    wanted = [flat(t) for t in a.text.split("|")]
    while time.time() < deadline:
        seen = flat(screen_text(a.name, a.shot))
        if any(w in seen for w in wanted):
            return
        if not pid(a.name):
            raise SystemExit(f"{a.name} stopped while waiting for {a.text!r}")
        time.sleep(1)
    raise SystemExit(f"timeout: {a.text!r} never appeared on {a.name}")


def run(a):
    """Run a command in the guest through guest/agent.py; the exit status is the command's."""
    s = socket.socket(socket.AF_UNIX)
    s.settimeout(a.timeout + 20)
    s.connect(os.path.join(folder(a.name), "cmd.sock"))
    command = sys.stdin.read() if a.command == "-" else a.command
    s.sendall(json.dumps({"user": a.user, "cmd": command, "timeout": a.timeout}).encode() + b"\n")
    answer = json.loads(s.makefile().readline())
    sys.stdout.write(answer["out"])
    sys.exit(answer["rc"])


def pid(name):
    try:
        with open(os.path.join(folder(name), "pid")) as f:
            p = int(f.read())
        os.kill(p, 0)
        return p
    except (OSError, ValueError):
        return None


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="action", required=True)
    s = sub.add_parser("start")
    s.add_argument("name")
    for opt, kw in (("--iso", {}), ("--kernel", {}), ("--initrd", {}), ("--append", {}),
                    ("--disk", {"action": "append"}), ("--extra", {"action": "append"}), ("--tests", {}), ("--results", {}),
                    ("--firmware", {"default": "uefi", "choices": ["uefi", "secureboot", "bios"]}),
                    ("--mem", {"type": int, "default": 6144}), ("--cpus", {"type": int, "default": 6}),
                    ("--net", {"default": "user", "choices": ["user", "none"]}), ("--ssh", {"type": int}),
                    ("--boot", {"default": "cdrom", "choices": ["cdrom", "disk"]}),
                    ("--iso-as", {"default": "usb", "choices": ["usb", "cdrom"]}), ("--gl", {"action": "store_true"}),
                    ("--poweroff-on-reboot", {"action": "store_true"})):
        s.add_argument(opt, **kw)
    for name in ("status", "stop", "kill", "reset"):
        sub.add_parser(name).add_argument("name")
    s = sub.add_parser("shot"); s.add_argument("name"); s.add_argument("file")
    s = sub.add_parser("type"); s.add_argument("name"); s.add_argument("text"); s.add_argument("--layout", default="us")
    s = sub.add_parser("key"); s.add_argument("name"); s.add_argument("keys", nargs="+")
    s = sub.add_parser("wait"); s.add_argument("name"); s.add_argument("text"); s.add_argument("--shot")
    s.add_argument("--timeout", type=int, default=180)
    sub.add_parser("read").add_argument("name")
    s = sub.add_parser("run"); s.add_argument("name"); s.add_argument("command"); s.add_argument("--user", default="root")
    s.add_argument("--timeout", type=int, default=120)
    a = p.parse_args()
    if a.action == "start":
        start(a)
    elif a.action == "run":
        run(a)
    elif a.action == "status":
        print(Qmp(a.name).cmd("query-status")["status"] if pid(a.name) else "off")
    elif a.action == "stop":
        Qmp(a.name).cmd("system_powerdown")
    elif a.action == "reset":
        Qmp(a.name).cmd("system_reset")
    elif a.action == "kill":
        if pid(a.name):
            os.kill(pid(a.name), signal.SIGTERM)
    elif a.action == "shot":
        Qmp(a.name).cmd("screendump", filename=os.path.abspath(a.file), format="png")
        time.sleep(0.4)
    elif a.action == "wait":
        wait(a)
    elif a.action == "read":
        print("\n".join(line for line in screen_text(a.name).splitlines() if line.strip()))
    elif a.action == "type":
        q = Qmp(a.name)
        for c in a.text:
            q.press(keys_for(c, a.layout))
    elif a.action == "key":
        q = Qmp(a.name)
        for k in a.keys:
            q.press(k.split("+"))


if __name__ == "__main__":
    main()
