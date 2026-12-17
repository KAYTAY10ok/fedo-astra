#!/usr/bin/env python3
"""Reference loader of desktop/hyprland/sessions/*.json, used by the live desktop test.

Usage: play_session.py <preset.json>      (inside a Hyprland session)
"""
import json
import subprocess
import sys
import time

SIDES = {"right": "r", "down": "d", "left": "l", "up": "u"}


def query(name):
    return json.loads(subprocess.run(["hyprctl", "-j", name], capture_output=True, text=True, check=True).stdout)


def dispatch(code):
    subprocess.run(["hyprctl", "dispatch", code], capture_output=True, text=True, check=True)


def opened(name, timeout=0.0):
    end = time.monotonic() + timeout
    while True:
        if any(client["class"] == name and client["mapped"] for client in query("clients")):
            return True
        if time.monotonic() >= end:
            return False
        time.sleep(0.05)


def focus(name):
    dispatch(f'hl.dsp.focus({{ window = "class:^({name})$" }})')


def play(preset):
    classes = {tile["id"]: tile["class"] for tile in preset["tiles"]}
    dispatch(f"hl.dsp.focus({{ workspace = {preset['workspace']} }})")
    spiral = query("activeworkspace").get("tiledLayout", "dwindle") == "dwindle"
    missing = []
    for tile in preset["tiles"]:
        if opened(tile["class"]):
            continue
        placed = spiral and "of" in tile and opened(classes[tile["of"]])
        if placed:
            focus(classes[tile["of"]])
            dispatch(f'hl.dsp.layout("preselect {SIDES[tile["split"]]}")')
        subprocess.Popen(tile["command"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
        if not opened(tile["class"], 6.0):
            missing.append(tile["id"])
            continue
        if placed:
            # dwindle: the first child of a split receives ratio/2 of the area.
            share = tile["size"] if tile["split"] in ("left", "up") else 1 - tile["size"]
            focus(tile["class"])
            dispatch(f'hl.dsp.layout("splitratio {2 * share:.3f} exact")')
    if opened(classes[preset["focus"]]):
        focus(classes[preset["focus"]])
    return missing


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as handle:
        absent = play(json.load(handle))
    print(json.dumps({"missing": absent}))
    sys.exit(1 if absent else 0)
