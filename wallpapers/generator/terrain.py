"""Mountains: fluvial erosion on a height grid, then a heightfield renderer with height fog."""
import functools
from dataclasses import dataclass

import numpy as np

from .noise import F, Noise, smoothstep
from .raster import blur, parallel

OFFSETS = [(dy, dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dy or dx]


def _resample(grid, size):
    n = grid.shape[0]
    t = np.linspace(0, n - 1, size)
    i = np.minimum(t.astype(int), n - 2)
    f = (t - i).astype(F)
    rows = grid[i] * (1 - f[:, None]) + grid[i + 1] * f[:, None]
    return rows[:, i] * (1 - f) + rows[:, i + 1] * f


def erode(seed, uplift, extent, levels, erodibility=5.0, talus=1.5, head=0.02, creep=0.02):
    """Grow a range by uplift against stream-power incision, coarse to fine.

    `uplift(x, z)` returns the uplift rate on coordinates in [0, 1]; `levels` is a list of
    (grid size, iterations, uplift per iteration). The drainage area is relaxed together with
    the altitude, so every step is a handful of array operations: this is what carves the
    branching valleys and knife-edge ridges that plain noise cannot produce. `head` is the
    drainage area (km2) at which slopes turn into channels, `creep` a slight diffusion.
    """
    noise, rng = Noise(seed), np.random.default_rng(seed)
    h = None
    for size, steps, lift in levels:
        z, x = np.mgrid[0:size, 0:size].astype(F) / F(size - 1)
        cell = extent / (size - 1)
        rate = np.clip(uplift(x, z), 0, None).astype(F)
        rough = noise.fbm(x * 9, z * 9, 5)
        soft = np.exp(F(1.1) * noise.fbm(x * 6 + 50, z * 6, 4)).astype(F) * F(erodibility)
        if h is None:
            h = rate * F(0.3) + F(0.12) * (rough + 1)
            area = np.full_like(h, cell * cell)
        else:
            h = _resample(h, size) + F(0.15 * cell) * noise.fbm(x * size / 5, z * size / 5, 2)
            area = _resample(area, size)
        edge = np.ones_like(h, bool)
        edge[1:-1, 1:-1] = False
        own = F(cell * cell)
        steep = F(talus) * (1 + F(0.5) * rough)
        for _ in range(steps):
            padded = np.pad(h, 1, mode="edge")
            best = np.zeros_like(h)
            best_h, best_d = h.copy(), np.full_like(h, cell)
            total = np.full_like(h, 1e-12)
            weights = []
            for dy, dx in OFFSETS:
                dist = F(cell * np.hypot(dy, dx))
                other = padded[1 + dy:size + 1 + dy, 1 + dx:size + 1 + dx]
                slope = (h - other) / dist
                np.maximum(slope, 0, out=slope)
                # Jitter hides the eight directions of the grid in the valley network.
                scored = slope * (F(0.7) + F(0.6) * rng.random(h.shape, F))
                better = scored > best
                best = np.where(better, scored, best)
                best_h = np.where(better, other, best_h)
                best_d = np.where(better, dist, best_d)
                slope *= slope
                slope *= slope
                weights.append(slope)
                total += slope
            share = area / total
            flow = np.full((size + 2, size + 2), own, F)
            for (dy, dx), weight in zip(OFFSETS, weights):
                flow[1 + dy:size + 1 + dy, 1 + dx:size + 1 + dx] += weight * share
            area = flow[1:-1, 1:-1]
            mean = sum(padded[1 + dy:size + 1 + dy, 1 + dx:size + 1 + dx] for dy, dx in OFFSETS) / 8
            carve = F(lift) * soft * (area + F(head)) ** F(0.45) / best_d
            h = (h + F(lift) * rate + carve * best_h) / (1 + carve)
            h = np.minimum(h, best_h + best_d * steep)
            h += F(creep) * (mean - h)
            h[edge] = 0
    return h.astype(F), area.astype(F)


def moonlit(h, cell, direction, elevation, reach):
    """Soft cast shadows (1 = lit) for a light at `elevation` (tangent) along `direction`."""
    dx, dz = np.array(direction, float) / np.hypot(*direction)
    size = h.shape[0]
    z, x = np.mgrid[0:size, 0:size]
    blocker = np.full_like(h, -1e3)
    step = 1.0
    travel = step
    while travel < reach / cell:
        sx = np.clip(np.round(x + dx * travel), 0, size - 1).astype(np.int32)
        sz = np.clip(np.round(z + dz * travel), 0, size - 1).astype(np.int32)
        np.maximum(blocker, h[sz, sx] - F(travel * cell * elevation), out=blocker)
        step *= 1.02
        travel += step
    return 1 - smoothstep(F(-0.02), F(0.10), blocker - h)


@dataclass
class View:
    width: int
    height: int
    x: float                       # camera position on the grid, km
    z: float
    camera: float                  # altitude, km
    heading: float = 0.0           # radians, 0 looks along +z
    horizon: float = 0.56          # screen fraction
    focal: float = 1.15            # in image widths
    near: float = 0.5
    far: float = 40.0
    sun: tuple = (-0.8, 0.5, 0.1)  # relative to the view direction
    ambient: float = 0.10
    light: float = 0.9
    rock: float = 0.14
    snow: float = 0.62
    snow_line: float = 1.4
    detail: float = 1.0
    fog_density: float = 0.30
    fog_falloff: float = 2.4
    fog_floor: float = 0.2
    haze: float = 0.018
    patches: float = 0.6
    seed: int = 1
    supersample: int = 2


_WORLD = {}


def _cubic(grid, x, z):
    """Cubic B-spline sampling: smooth normals, no grid pattern."""
    size = grid.shape[0]
    x, z = np.clip(x, 2, size - 4), np.clip(z, 2, size - 4)
    i, j = x.astype(np.int32), z.astype(np.int32)
    fx, fz = (x - i).astype(F), (z - j).astype(F)

    def weights(f):
        g = 1 - f
        return (g * g * g / 6, (3 * f * f * f - 6 * f * f + 4) / 6,
                (3 * g * g * g - 6 * g * g + 4) / 6, f * f * f / 6)

    wx, wz = weights(fx), weights(fz)
    flat = grid.ravel()
    base = (j - 1) * size + (i - 1)
    total = np.zeros_like(fx)
    for r in range(4):
        row = base + r * size
        line = wx[0] * flat[row] + wx[1] * flat[row + 1] + wx[2] * flat[row + 2] + wx[3] * flat[row + 3]
        total += wz[r] * line
    return total


def _linear(grid, x, z):
    size = grid.shape[0]
    x, z = np.clip(x, 0, size - 2), np.clip(z, 0, size - 2)
    i, j = x.astype(np.int32), z.astype(np.int32)
    fx, fz = (x - i).astype(F), (z - j).astype(F)
    flat, base = grid.ravel(), j * size + i
    top = flat[base] * (1 - fx) + flat[base + 1] * fx
    low = flat[base + size] * (1 - fx) + flat[base + size + 1] * fx
    return top * (1 - fz) + low * fz


def _columns(view, span):
    """Render one block of columns; returns (shade, distance, altitude, coverage) at full size."""
    h, cell = _WORLD["h"], _WORLD["cell"]
    noise, air = Noise(view.seed + 7), Noise(view.seed + 101)
    ss = view.supersample
    w, rows = view.width * ss, view.height * ss
    focal = view.focal * w
    cols = np.arange(*span, dtype=F)
    ray = ((cols + F(0.5)) / w - F(0.5)) / F(view.focal)
    ch, sh = F(np.cos(view.heading)), F(np.sin(view.heading))

    def world(side, depth):
        return F(view.x) + side * ch + depth * sh, F(view.z) - side * sh + depth * ch

    def altitude(x, z, foot):
        base = _cubic(h, x / cell, z / cell)
        rough = np.clip(base * F(0.9), F(0.10), 1) * F(view.detail)
        wave, amp, total = cell * 5.0, cell * 0.62, base
        u, v = x, z
        for octave in range(6):
            # An octave fades out before it becomes smaller than the pixels that sample it.
            keep = np.clip(F(wave) / foot * F(0.5) - F(0.6), 0, 1)
            if not keep.any():
                break
            n = noise.gradient(u / F(wave) + 31, v / F(wave) + 11)
            total = total + F(amp) * rough * keep * (F(0.32) - np.abs(n)) * F(1.6)
            u, v = F(0.8) * u + F(0.6) * v, F(-0.6) * u + F(0.8) * v
            wave *= 0.47
            amp *= 0.50
        return total

    # 1. March every column front to back and keep the running skyline.
    count = int(np.log(view.far / view.near) * focal / (3.0 * ss))
    depth = (view.near * np.exp(np.linspace(0, np.log(view.far / view.near), count))).astype(F)
    depth = depth[None, :]
    x, z = world(ray[:, None] * depth, depth)
    alt = altitude(x, z, depth / F(focal))
    skyline = np.maximum.accumulate((alt - F(view.camera)) / depth, axis=1)

    # 2. One ray per pixel: the first depth at which the skyline passes it is the hit.
    tangent = ((view.horizon * rows - (np.arange(rows) + 0.5)) / focal).astype(F)
    order = np.arange(count, dtype=F)
    dist = np.empty((rows, len(cols)), F)
    cover = np.empty((rows, len(cols)), F)
    for c in range(len(cols)):
        hit = np.interp(tangent, skyline[c], order)
        dist[:, c] = np.interp(hit, order, depth[0])
        cover[:, c] = tangent <= skyline[c, -1]
    del x, z, alt, skyline

    # 3. Deferred shading with normals measured over the footprint of the pixel.
    side = ray[None, :] * dist
    x, z = world(side, dist)
    foot = dist / F(focal)
    eps = np.maximum(foot * F(1.4), F(1e-4))
    alt = altitude(x, z, foot)
    gx = (altitude(x + eps, z, foot) - alt) / eps
    gz = (altitude(x, z + eps, foot) - alt) / eps
    inv = 1 / np.sqrt(gx * gx + gz * gz + 1)
    sx, sy, sz = np.array(view.sun) / np.linalg.norm(view.sun)
    sx, sz = sx * ch + sz * sh, -sx * sh + sz * ch
    direct = np.clip((-gx * F(sx) + F(sy) - gz * F(sz)) * inv, 0, None)
    direct *= _linear(_WORLD["lit"], x / cell, z / cell)
    open_sky = _linear(_WORLD["open"], x / cell, z / cell)
    white = smoothstep(F(0.50), F(0.74), inv + F(0.10) * (alt - F(view.snow_line)))
    white = white * smoothstep(F(view.snow_line - 0.7), F(view.snow_line + 0.4),
                               alt + F(0.5) * noise.fbm(x * 3, z * 3, 3))
    albedo = F(view.rock) + F(view.snow - view.rock) * white
    shade = albedo * (F(view.ambient) * open_sky * (F(0.4) + F(0.6) * inv) + F(view.light) * direct)

    # 4. Mist: exponential height fog integrated along the ray, broken into drifting banks.
    low, high = np.maximum(alt - F(view.fog_floor), F(-1.5)), F(view.camera - view.fog_floor)
    b = F(view.fog_falloff)
    delta = low - high
    delta = np.where(np.abs(delta) < 1e-3, F(1e-3), delta)
    column = np.exp(-b * high) * (1 - np.exp(-b * delta)) / (b * delta)
    bank = np.clip(1 + F(view.patches) * 2 * air.fbm(x * F(0.35) + 3, z * F(0.22) + 8, 4), F(0.12), None)
    path = dist * np.sqrt(1 + ray[None, :] ** 2)
    through = np.exp(-path * (F(view.fog_density) * column * bank + F(view.haze)))

    def reduce(values):
        r, c = values.shape
        return values.reshape(r // ss, ss, c // ss, ss).mean((1, 3))

    return tuple(map(reduce, (shade * cover, through * cover, cover, dist * cover)))


def render(world, extent, view):
    """Return a dict of float images: shade, through (fog transmittance), cover, dist.

    `shade` and `through` are premultiplied by `cover`, the ground coverage of the pixel, so
    the caller composites: shade * T + mist * (cover - T) + sky * (1 - cover).
    """
    cell = extent / (world.shape[0] - 1)
    ch, sh = np.cos(view.heading), np.sin(view.heading)
    sx, sy, sz = view.sun
    direction = (sx * ch + sz * sh, -sx * sh + sz * ch)
    _WORLD.update(
        h=world, cell=cell,
        lit=moonlit(world, cell, direction, sy / np.hypot(sx, sz), 6.0).astype(F),
        open=np.clip(0.75 + 1.1 * (world - blur(world, 0.5 / cell)), 0.25, 1.25).astype(F),
    )
    w = view.width * view.supersample
    step = 64 * view.supersample
    spans = [(a, min(a + step, w)) for a in range(0, w, step)]
    blocks = parallel(functools.partial(_columns, view), spans)
    names = ("shade", "through", "cover", "dist")
    return {n: np.concatenate([b[i] for b in blocks], axis=1) for i, n in enumerate(names)}
