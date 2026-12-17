#!/usr/bin/python3
"""Command channel for the test VMs only: started by hand from the test disk, never installed.

Reads one JSON object per line from the virtio port {"user": "root"|NAME, "cmd": "...", "timeout": s}
and answers {"rc": N, "out": "..."}. For a user, the command gets the environment of the running session.
"""
import json
import os
import pwd
import subprocess

PORT = "/dev/virtio-ports/noctis.cmd"


def environment(name):
    account = pwd.getpwnam(name)
    env = {"HOME": account.pw_dir, "USER": name, "LOGNAME": name, "SHELL": "/bin/bash", "LANG": "fr_CH.UTF-8",
           "PATH": "/usr/local/bin:/usr/bin:/usr/sbin", "XDG_RUNTIME_DIR": f"/run/user/{account.pw_uid}",
           "DBUS_SESSION_BUS_ADDRESS": f"unix:path=/run/user/{account.pw_uid}/bus"}
    for pid in filter(str.isdigit, os.listdir("/proc")):      # the desktop shell knows the whole session
        try:
            if os.stat(f"/proc/{pid}").st_uid != account.pw_uid:
                continue
            if open(f"/proc/{pid}/comm").read().strip() not in ("qs", "quickshell", "plasmashell"):
                continue
            for item in open(f"/proc/{pid}/environ", "rb").read().decode(errors="replace").split("\0"):
                key, _, value = item.partition("=")
                if key:
                    env[key] = value
            break
        except OSError:
            continue
    return env


def main():
    with open(PORT, "r+b", buffering=0) as port:
        buffer = b""
        while True:
            chunk = port.read(65536)
            if not chunk:
                import time
                time.sleep(0.2)
                continue
            buffer += chunk
            while b"\n" in buffer:
                line, buffer = buffer.split(b"\n", 1)
                request = json.loads(line)
                name = request.get("user", "root")
                extra = {} if name == "root" else {"user": name, "group": pwd.getpwnam(name).pw_gid,
                                                   "extra_groups": os.getgrouplist(name, pwd.getpwnam(name).pw_gid)}
                try:
                    done = subprocess.run(["bash", "-c", request["cmd"]], env=environment(name), cwd="/", **extra,
                                          stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                          timeout=request.get("timeout", 120))
                    answer = {"rc": done.returncode, "out": done.stdout.decode(errors="replace")}
                except subprocess.TimeoutExpired as e:
                    answer = {"rc": 124, "out": (e.stdout or b"").decode(errors="replace")}
                data = json.dumps(answer).encode() + b"\n"
                while data:
                    data = data[port.write(data):]


main()
