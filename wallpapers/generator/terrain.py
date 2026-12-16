"""Misty mountain renderer: a column-wise heightfield march with analytic height fog."""
import functools
import math
from array import array
from dataclasses import dataclass

from .noise import Noise, smoothstep
from .raster import parallel


@dataclass
class Scene:
    seed: int
    width: int
    height: int
    horizon: float = 0.56          # screen fraction
    focal: float = 1.15            # in image widths
    camera: float = 1.1            # camera altitude
    near: float = 3.0
    far: float = 90.0
    relief: float = 2.3            # overall mountain height
    scale: float = 0.16            # terrain frequency
    peaks: tuple = ()              # (x, z, radius, height) bumps that compose the picture
    valley: float = 0.55           # foreground flattening
    crest: float = 0.55            # strength of the sharp aretes on the peaks
    near_veil: float = 0.25        # how bright the mist is close to the camera
    fog_density: float = 0.085
    fog_falloff: float = 1.15
    fog_floor: float = 0.0         # altitude of the mist sheet
    haze: float = 0.006            # altitude-independent haze
    sun: tuple = (-0.55, 0.55, -0.35)
    ambient: float = 0.05
    moonlight: float = 0.5
    fill: float = 0.10             # weak opposite light that keeps relief in the shadows
    snow: float = 0.5
    snow_line: float = 1.6
    sky_top: float = 0.03
    sky_low: float = 0.30
    sky_curve: float = 1.6
    glow: tuple = (0.62, 0.50, 0.30, 0.25)  # x, y, radius, strength of the light behind the haze
    clouds: float = 0.06
    stars: float = 0.0
    detail: float = 2.4            # depth step, in projected pixels


def sky_value(scene, noise, px, py):
    """Sky luminance at a screen fraction (px, py), without stars."""
    t = min(1.0, max(0.0, py / scene.horizon))
    base = scene.sky_top + (scene.sky_low - scene.sky_top) * t ** scene.sky_curve
    gx, gy, radius, strength = scene.glow
    aspect = scene.width / scene.height
    d2 = ((px - gx) * aspect) ** 2 + (py - gy) ** 2
    base += strength * math.exp(-d2 / (2 * radius * radius))
    if scene.clouds:
        n = noise.fbm(px * 3.1 + 40, py * 11.0 + 3, 5)
        base *= 1 + scene.clouds * 3 * n
    return base


ROWS_PER_PIXEL = 2     # vertical supersampling: ridge lines are mostly horizontal edges
STEEPEST = 3.2         # bound used to skip ground that cannot rise into view
SLACK = 0.16           # altitude the finest octaves may add


def _column(scene, col):
    noise = Noise(scene.seed)
    air = Noise(scene.seed + 101)
    w, h = scene.width, scene.height * ROWS_PER_PIXEL
    focal = scene.focal * w * ROWS_PER_PIXEL
    horizon = scene.horizon * h
    px = (col + 0.5) / w
    ray = (px - 0.5) / scene.focal
    stride = scene.detail / (scene.focal * w)
    slant = math.sqrt(1 + ray * ray)
    sx, sy, sz = scene.sun
    norm = math.sqrt(sx * sx + sy * sy + sz * sz)
    sx, sy, sz = sx / norm, sy / norm, sz / norm
    s, relief, peaks, valley = scene.scale, scene.relief, scene.peaks, scene.valley
    eroded, ridge_noise, crest = noise.eroded, noise.gradient, scene.crest

    def altitude(x, z, octaves):
        ground = eroded(x * s + 31.7, z * s + 11.3, octaves) * 0.5 + 0.35
        lift = 0.0
        for ax, az, radius, top in peaks:
            d2 = ((x - ax) ** 2 + (z - az) ** 2) / (radius * radius)
            if d2 < 16:
                # A cusp rather than a bell: summits stay pointed.
                lift += top * math.exp(-1.15 * d2 ** 0.62)
        grow = valley + (1 - valley) * min(1.0, z / 34.0)
        if lift > 0.02:
            rx, rz, amp, keep, aretes = x * 0.17 + 5.1, z * 0.17 + 1.7, 0.5, 1.0, 0.0
            for _ in range(octaves - 2):
                r = 1 - abs(ridge_noise(rx, rz)) * 1.9
                r = r * r if r > 0 else 0.0
                aretes += amp * r * keep
                keep = min(1.0, r * 1.4)
                amp *= 0.46
                rx, rz = 1.63 * rx - 1.21 * rz + 3.1, 1.21 * rx + 1.63 * rz + 7.7
            lift *= 1 - crest + crest * 1.7 * aretes
        return relief * ground * grow + lift

    fog_b = scene.fog_falloff
    cam = scene.camera

    def transmittance(top, dist, x, z):
        low = top - scene.fog_floor
        high = cam - scene.fog_floor
        delta = low - high
        if abs(delta) < 1e-4:
            column = math.exp(-fog_b * high)
        else:
            column = (math.exp(-fog_b * high) - math.exp(-fog_b * low)) / (fog_b * delta)
        patch = 1 + 0.55 * air.fbm(x * 0.11 + 3.0, z * 0.07 + 8.0, 3)
        return math.exp(-dist * (scene.fog_density * column * max(0.15, patch) + scene.haze))

    lum = array("f", bytes(4 * h))
    depth = array("f", bytes(4 * h))
    top_row = float(h)
    z = scene.near
    last = None
    fog_row = horizon / h
    while z < scene.far and top_row > 0:
        x = ray * z
        # Cheap test first: the octaves left out cannot lift the ground by more than SLACK.
        hidden = cam + (horizon - top_row) / focal * z - altitude(x, z, 6)
        if hidden > SLACK:
            last = None
            z += max((hidden - SLACK) / STEEPEST, z * stride, 0.002)
            continue
        octaves = 12 if z < 14 else 11 if z < 34 else 10
        alt = altitude(x, z, octaves)
        row = horizon - focal * (alt - cam) / z
        if row < top_row:
            eps = 0.0011 * z
            hx = (altitude(x + eps, z, octaves) - alt) / eps
            hz = (altitude(x, z + eps, octaves) - alt) / eps
            inv = 1 / math.sqrt(hx * hx + hz * hz + 1)
            light = max(0.0, (-hx * sx + sy - hz * sz) * inv)
            steep = inv
            white = smoothstep(0.50, 0.78, steep + 0.18 * (alt - scene.snow_line))
            white *= smoothstep(scene.snow_line - 1.0, scene.snow_line + 0.5, alt)
            grit = ridge_noise(x * 23.0, z * 23.0 + alt * 31.0)
            albedo = (0.10 + scene.snow * white) * (1 + 0.28 * grit)
            back = max(0.0, (hx * sx * 0.8 + 0.45 + hz * 0.5) * inv)
            shade = albedo * (scene.ambient + scene.moonlight * light + scene.fill * back)
            through = transmittance(alt, z * slant, x, z)
            veil = sky_value(scene, air, px, fog_row)
            veil *= scene.near_veil + (1 - scene.near_veil) * smoothstep(2.0, 30.0, z)
            value = shade * through + veil * (1 - through)
            if last is None:
                last = value
            lo = max(0, int(math.ceil(row - 0.5)))
            hi = int(math.ceil(top_row - 0.5))
            span = max(1e-6, top_row - row)
            for y in range(lo, min(hi, h)):
                f = min(1.0, (top_row - (y + 0.5)) / span)
                lum[y] = last + (value - last) * f
                depth[y] = z
            last = value
            top_row = row
        else:
            last = None
        z += max(0.002, z * stride)
    sky_end = max(0, int(math.ceil(top_row - 0.5)))
    for y in range(sky_end):
        lum[y] = sky_value(scene, air, px, (y + 0.5) / h)
        depth[y] = 1e6
    return lum, depth


def render(scene):
    """Return (rows of luminance, rows of depth) as lists of float arrays."""
    cols = parallel(functools.partial(_column, scene), range(scene.width))
    lum, depth = [], []
    for y in range(0, scene.height * ROWS_PER_PIXEL, ROWS_PER_PIXEL):
        lum.append(array("f", ((c[0][y] + c[0][y + 1]) * 0.5 for c in cols)))
        depth.append(array("f", (c[1][y] for c in cols)))
    return lum, depth
