"""Row-parallel float rasteriser and the bridge to ImageMagick."""
import functools
import multiprocessing
import os
import random
import subprocess
import sys
from array import array

JOBS = max(1, os.cpu_count() or 1)


def magick(*args, stdin=None):
    """Run ImageMagick and return stdout."""
    done = subprocess.run(["magick", *map(str, args)], input=stdin, capture_output=True)
    if done.returncode:
        raise RuntimeError("magick " + " ".join(map(str, args)) + "\n" + done.stderr.decode())
    return done.stdout


def svg_to_png(svg_text, out, width, height):
    subprocess.run(
        ["rsvg-convert", "--unlimited", "-w", str(width), "-h", str(height), "-o", str(out)],
        input=svg_text.encode(), check=True,
    )


def parallel(func, items, chunk=None):
    """Ordered map over a process pool. `func` must be picklable (a module-level partial)."""
    items = list(items)
    if JOBS == 1:
        return [func(i) for i in items]
    ctx = multiprocessing.get_context("fork")
    with ctx.Pool(JOBS) as pool:
        return pool.map(func, items, chunk or max(1, len(items) // (JOBS * 8)))


def to_u16(values):
    return array("H", [0 if v <= 0 else 65535 if v >= 1 else int(v * 65535) for v in values])


def write_pgm16(path, width, height, rows):
    """`rows` is an iterable of array('H'); PGM is big-endian."""
    with open(path, "wb") as out:
        out.write(f"P5\n{width} {height}\n65535\n".encode())
        for row in rows:
            if sys.byteorder == "little":
                row = array("H", row)
                row.byteswap()
            out.write(row.tobytes())


def read_gray16(path, *ops):
    """Return (width, height, bytes) after optional ImageMagick operations."""
    width, height = map(int, magick(path, *ops, "-format", "%w %h", "info:").split())
    raw = magick(path, *ops, "-colorspace", "Gray", "-depth", "16", "-endian", "LSB", "gray:-")
    return width, height, raw


_FRAME = {}


def _quantise(grain, seed, y):
    width, raw = _FRAME["width"], _FRAME["raw"]
    row = array("H")
    row.frombytes(raw[y * width * 2:(y + 1) * width * 2])
    rand = random.Random(seed * 1_000_003 + y).random
    out = bytearray(width)
    for x, value in enumerate(row):
        # Triangular noise: one LSB removes banding, `grain` adds film texture on top.
        level = value / 257.0 + (rand() - rand()) * grain
        out[x] = 0 if level < 0 else 255 if level > 255 else int(level + 0.5)
    return bytes(out)


def finish(source, target, shadows, highlights, grain=1.0, seed=1, ops=()):
    """Quantise a 16-bit master to an 8-bit indexed PNG with a two-tone palette.

    The palette carries the (barely perceptible) tint, so a toned image costs the same as a
    plain grayscale one.
    """
    width, height, raw = read_gray16(source, *ops)
    _FRAME.update(width=width, raw=raw)
    rows = parallel(functools.partial(_quantise, grain, seed), range(height))
    palette = bytearray()
    for i in range(256):
        t = i / 255
        for lo, hi in zip(shadows, highlights):
            palette.append(min(255, max(0, round(i + lo * (1 - t) * min(1, i / 24) + hi * t))))
    write_png(target, width, height, rows, bytes(palette))


def write_png(target, width, height, rows, palette):
    import struct
    import zlib

    def chunk(tag, data):
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    packer = zlib.compressobj(9, zlib.DEFLATED, 15, 9, zlib.Z_FILTERED)
    data = bytearray()
    for row in rows:
        data += packer.compress(b"\x00" + row)
    data += packer.flush()
    with open(target, "wb") as out:
        out.write(b"\x89PNG\r\n\x1a\n")
        out.write(chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 3, 0, 0, 0)))
        out.write(chunk(b"PLTE", palette))
        out.write(chunk(b"IDAT", bytes(data)))
        out.write(chunk(b"IEND", b""))
