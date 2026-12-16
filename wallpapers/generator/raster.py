"""Image helpers: blur, resampling, dithered palette PNG output, ImageMagick and rsvg bridges."""
import multiprocessing
import os
import struct
import subprocess
import zlib

import numpy as np

F = np.float32
JOBS = max(1, min(6, (os.cpu_count() or 2) // 2))


def parallel(func, items):
    """Ordered map over a process pool. `func` must be picklable."""
    items = list(items)
    if JOBS == 1 or len(items) < 2:
        return [func(i) for i in items]
    with multiprocessing.get_context("fork").Pool(min(JOBS, len(items))) as pool:
        return pool.map(func, items, 1)


def grid(width, height):
    """Pixel-centre coordinates as fractions of the HEIGHT (so shapes keep their aspect)."""
    y, x = np.mgrid[0:height, 0:width].astype(F)
    return (x + F(0.5)) / height, (y + F(0.5)) / height


def blur(image, sigma, sigma_y=None):
    """Gaussian blur in the frequency domain, with mirrored borders."""
    sigma_y = sigma if sigma_y is None else sigma_y
    py = min(image.shape[0] - 1, int(3 * sigma_y) + 1)
    px = min(image.shape[1] - 1, int(3 * sigma) + 1)
    padded = np.pad(image, ((py, py), (px, px)), mode="reflect")
    h, w = padded.shape
    ky = np.exp(-2 * (np.pi * sigma_y * np.fft.fftfreq(h)) ** 2).astype(F)[:, None]
    kx = np.exp(-2 * (np.pi * sigma * np.fft.rfftfreq(w)) ** 2).astype(F)[None, :]
    out = np.fft.irfft2(np.fft.rfft2(padded) * ky * kx, s=(h, w)).astype(F)
    return out[py:py + image.shape[0], px:px + image.shape[1]]


def glow(image, sigma, down=4):
    """Wide blur computed on a reduced copy."""
    h, w = image.shape
    h2, w2 = h // down * down, w // down * down
    small = image[:h2, :w2].reshape(h2 // down, down, w2 // down, down).mean((1, 3))
    return resize(blur(small, sigma / down), w, h)


def resize(image, width, height):
    """Bilinear resampling that keeps pixel centres aligned."""
    h, w = image.shape
    y = np.clip((np.arange(height) + 0.5) * h / height - 0.5, 0, h - 1)
    x = np.clip((np.arange(width) + 0.5) * w / width - 0.5, 0, w - 1)
    y0, x0 = np.minimum(y.astype(int), h - 2), np.minimum(x.astype(int), w - 2)
    fy, fx = (y - y0).astype(F)[:, None], (x - x0).astype(F)[None, :]
    rows = image[:, x0] * (1 - fx) + image[:, x0 + 1] * fx
    return (rows[y0] * (1 - fy) + rows[y0 + 1] * fy).astype(F)


def shoulder(image, start=0.75):
    """Compress highlights smoothly into [start, 1) instead of clipping them."""
    over = np.maximum(image - start, 0) / (1 - start)
    return np.where(image > start, start + (1 - start) * (1 - np.exp(-over)), image).astype(F)


def quantise(image, grain, seed):
    """8-bit levels with triangular noise: one LSB removes banding, more adds film texture."""
    rng = np.random.default_rng(seed)
    noise = rng.random(image.shape, F) - rng.random(image.shape, F)
    return np.clip(image * 255 + noise * F(grain) + F(0.5), 0, 255).astype(np.uint8)


def tone_palette(shadows, highlights):
    """256-entry RGB ramp carrying a barely perceptible tint, given as channel offsets."""
    t = np.arange(256) / 255
    ramp = np.zeros((256, 3), np.uint8)
    for c in range(3):
        value = np.arange(256) + shadows[c] * (1 - t) * np.minimum(1, t * 10) + highlights[c] * t
        ramp[:, c] = np.clip(np.round(value), 0, 255)
    return ramp


def write_png(target, indices, palette):
    """Indexed PNG: a toned image costs the same as a plain grayscale one."""
    height, width = indices.shape

    def chunk(tag, data):
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    raw = np.zeros((height, width + 1), np.uint8)
    raw[:, 1:] = indices
    data = zlib.compressobj(9, zlib.DEFLATED, 15, 9, zlib.Z_FILTERED)
    packed = data.compress(raw.tobytes()) + data.flush()
    with open(target, "wb") as out:
        out.write(b"\x89PNG\r\n\x1a\n")
        out.write(chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 3, 0, 0, 0)))
        out.write(chunk(b"PLTE", palette.tobytes()))
        out.write(chunk(b"IDAT", packed))
        out.write(chunk(b"IEND", b""))


def finish(image, target, shadows=(0, 0, 0), highlights=(0, 0, 0), grain=1.0, seed=1):
    write_png(target, quantise(image, grain, seed), tone_palette(shadows, highlights))


def svg_to_gray(svg_text, width, height):
    """Rasterise an SVG on black and return its luminance as floats."""
    png = subprocess.run(
        ["rsvg-convert", "--unlimited", "-w", str(width), "-h", str(height), "-b", "black"],
        input=svg_text.encode(), check=True, capture_output=True,
    ).stdout
    raw = subprocess.run(
        ["magick", "png:-", "-colorspace", "Gray", "-depth", "16", "-endian", "LSB", "gray:-"],
        input=png, check=True, capture_output=True,
    ).stdout
    return np.frombuffer(raw, "<u2").reshape(height, width).astype(F) / F(65535)
