#!/usr/bin/env python3
"""Render the Noctis wallpapers from code: no photograph, no model, only fixed seeds.

Usage: build.py [--out DIR] [--list] [NAME ...]
Without a name everything is rendered (stills 3840x2160, loops 1920x1080, one GIF) and index.json
is rewritten. Needs python3-numpy and ffmpeg; about two gigabytes of memory.
The eroded height map is cached in $NOCTIS_WALLPAPER_CACHE (default /tmp/noctis-wallpapers).
"""
import argparse
import json
import os
import pathlib
import shutil
import sys
import time

sys.dont_write_bytecode = True
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from generator import loops, raster, scenes  # noqa: E402

LICENSE = "CC-BY-SA-4.0"
LIMIT = 60 * 10 ** 6

# file: (renderer, title, scheme, tags)
CATALOGUE = {
    "noctis-nightfall.png": ("nightfall", "Tombée de la nuit", "dark", ["montagnes", "brume", "lune"]),
    "noctis-ridges.png": ("ridges", "Crêtes", "dark", ["montagnes", "brume"]),
    "noctis-dawn.png": ("dawn", "Aube", "light", ["montagnes", "brume", "clair"]),
    "noctis-graphite.png": ("graphite", "Graphite", "dark", ["abstrait", "métal"]),
    "noctis-skyline.png": ("skyline", "Ville sous la pluie", "dark", ["ville", "pluie", "reflets"]),
    "noctis-contours.png": ("contours", "Courbes de niveau", "dark", ["abstrait", "carte", "lignes"]),
    "noctis-tide.png": ("tide", "Marée", "dark", ["mer", "lune", "reflets"]),
    "noctis-orbit.png": ("orbit", "Orbite", "dark", ["espace", "globe", "lignes"]),
    "noctis-starfield.png": ("starfield", "Voie lactée", "dark", ["espace", "étoiles"]),
    "noctis-mist.webm": ("mist", "Brume en mouvement", "dark", ["montagnes", "brume", "lune", "animé"]),
    "noctis-orbit.webm": ("orbit", "Orbite en mouvement", "dark", ["espace", "globe", "lignes", "animé"]),
    "noctis-snow.gif": ("snow", "Neige en pixels", "dark", ["montagnes", "neige", "pixel art", "animé"]),
}

# Plasma finds the default wallpaper of a global theme only as a package of its own.
PLASMA = {"noctis-nightfall.png": "Noctis", "noctis-dawn.png": "NoctisLight"}


def kind(file):
    return {".png": "image", ".webm": "video", ".gif": "gif"}[pathlib.PurePath(file).suffix]


def write_index(out):
    rows = [{"file": file, "title": title, "type": kind(file), "scheme": scheme, "tags": tags, "license": LICENSE}
            for file, (_, title, scheme, tags) in CATALOGUE.items()]
    text = "[\n" + ",\n".join("  " + json.dumps(row, ensure_ascii=False) for row in rows) + "\n]\n"
    (out / "index.json").write_text(text, encoding="utf-8", newline="\n")


def render(file, out):
    renderer = CATALOGUE[file][0]
    partial = out / f".{file}.part{pathlib.PurePath(file).suffix}"
    if kind(file) == "image":
        image, options = scenes.STILLS[renderer](3840, 2160)
        raster.finish(image, partial, **options)
    else:
        loops.LOOPS[renderer](partial)
    os.replace(partial, out / file)
    if file in PLASMA and out == HERE:
        package = HERE.parent / "desktop/kde/rootfs/usr/share/wallpapers" / PLASMA[file] / "contents/images"
        package.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(out / file, package / "3840x2160.png")


def main():
    parser = argparse.ArgumentParser(description="Render the Noctis wallpapers.")
    parser.add_argument("names", nargs="*", metavar="NAME", help="file names of the catalogue (default: all)")
    parser.add_argument("--out", type=pathlib.Path, default=HERE, help="output folder")
    parser.add_argument("--list", action="store_true", help="print the catalogue and stop")
    options = parser.parse_args()
    if options.list:
        print("\n".join(CATALOGUE))
        return
    unknown = [name for name in options.names if name not in CATALOGUE]
    if unknown:
        parser.error(f"unknown wallpaper: {', '.join(unknown)}")
    if hasattr(os, "nice"):
        os.nice(max(0, 15 - os.nice(0)))
    out = options.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    for file in options.names or CATALOGUE:
        start = time.monotonic()
        render(file, out)
        print(f"{file}: {(out / file).stat().st_size / 10 ** 6:.1f} MB, {time.monotonic() - start:.0f} s", flush=True)
    write_index(out)
    total = sum((out / file).stat().st_size for file in CATALOGUE if (out / file).exists())
    print(f"total: {total / 10 ** 6:.1f} MB")
    if total > LIMIT:
        sys.exit(f"the wallpapers exceed {LIMIT // 10 ** 6} MB")


if __name__ == "__main__":
    main()
