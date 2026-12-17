"""The still images. Every function returns (image in [0, 1], finishing options)."""
import os
import pathlib
import zlib

import numpy as np

from . import terrain
from .noise import F, Noise, smoothstep
from .raster import blur, glow, grid, resize, shoulder

NEUTRAL = dict(shadows=(0, 0, 1), highlights=(-1, -1, 0))
COOL = dict(shadows=(-1, 0, 3), highlights=(-3, -1, 1))
WARM = dict(shadows=(1, 0, 0), highlights=(0, -2, -5))

EXTENT = 40.0
LEVELS = [(128, 400, .03), (256, 250, .02), (512, 200, .015), (1024, 100, .01), (2048, 30, .005)]


# --- shared elements ---------------------------------------------------------------------------

def range_map(name, seed, base, peaks):
    """Eroded 40 km x 40 km height map raised under `peaks` (x, z, radius, rate in map units)."""
    cache = pathlib.Path(os.environ.get("NOCTIS_WALLPAPER_CACHE", "/tmp/noctis-wallpapers"))
    key = f"{name}-{zlib.crc32(repr((seed, base, peaks, LEVELS)).encode()):08x}.npy"
    if (cache / key).exists():
        return np.load(cache / key)
    noise = Noise(seed)

    def uplift(x, z):
        border = (smoothstep(0, .10, x) * smoothstep(0, .10, 1 - x)
                  * smoothstep(0, .10, z) * smoothstep(0, .10, 1 - z))
        rate = np.full_like(x, base)
        for px, pz, radius, top in peaks:
            d = np.hypot(x - px, z - pz) / radius
            rate = rate + top * np.exp(-F(1.2) * d ** F(1.5))
        return border * rate * (1 + F(0.9) * noise.fbm(x * 6, z * 6, 4))

    height, _ = terrain.erode(seed, uplift, EXTENT, LEVELS)
    cache.mkdir(parents=True, exist_ok=True)
    np.save(cache / key, height)
    return height


def crescent(width, height, cx, cy, radius, angle, thin=0.80):
    """Anti-aliased crescent and its full disc; positions are fractions of the height."""
    x, y = grid(width, height)
    u, v = (x - cx) / radius, (y - cy) / radius
    u, v = u * np.cos(angle) + v * np.sin(angle), -u * np.sin(angle) + v * np.cos(angle)
    px = F(radius * height)
    r = np.sqrt(u * u + v * v)
    disc = np.clip((1 - r) * px + F(0.5), 0, 1)
    edge = thin * np.sqrt(np.clip(1 - v * v, 0, 1))
    lit = np.clip((u - edge) * px * F(0.22), 0, 1)
    tone = Noise(4).fbm(u * 2.1 + 9, v * 2.1, 5)
    return disc * lit * (F(0.92) + F(0.25) * tone), disc * (1 + F(0.9) * tone)


def star_layer(width, height, seed, count, floor=0.02, top=1.0, slope=1.5, density=None):
    """Stars with a power-law brightness distribution, splatted as small Gaussians."""
    rng = np.random.default_rng(seed)
    scale = height / 2160
    x, y = rng.random(count) * width, rng.random(count) * height
    power = floor * (1 - rng.random(count) * (1 - (floor / top) ** slope)) ** (-1 / slope)
    if density is not None:
        keep = rng.random(count) < density[y.astype(int), x.astype(int)]
        x, y, power = x[keep], y[keep], power[keep]
    sigma = np.maximum(0.55, scale * (0.62 + 0.75 * np.sqrt(power / top)))
    # Below one pixel the energy, not the size, carries the brightness.
    power = power * np.minimum(1, (scale * 1.15 / sigma)) ** 0.5
    out = np.zeros((height + 16, width + 16), F)
    ix, iy = x.astype(int), y.astype(int)
    for dy in range(-6, 7):
        for dx in range(-6, 7):
            d2 = (ix + dx + 0.5 - x) ** 2 + (iy + dy + 0.5 - y) ** 2
            np.add.at(out, (iy + dy + 8, ix + dx + 8), power * np.exp(-d2 / (2 * sigma * sigma)))
    return out[8:-8, 8:-8]


def compose(parts, sky, mist):
    cover = parts["cover"]
    ground = parts["shade"] * parts["through"] / np.maximum(cover, F(1e-3))
    return ground + mist * (cover - parts["through"]) + sky * (1 - cover)


def drifting(noise, u, v, turn, travel, octaves):
    """Noise carried by the wind that returns to its first state after one turn.

    Two independent fields take over from each other; each one jumps back to its starting point
    while its weight is zero. The weights keep the variance constant, so nothing pulses.
    """
    a = np.sin(np.pi * turn) ** 2
    b = 1 - a
    scale = 1 / np.hypot(a, b)
    total = np.zeros(np.broadcast(u, v).shape, F)
    for weight, phase, origin in ((a, turn, 0.0), (b, (turn + .5) % 1, 37.0)):
        if weight > 1e-4:
            shift = F(travel * (phase - .5))
            swell = F(.16 * np.sin(2 * np.pi * phase))
            total += F(weight * scale) * noise.fbm(u - shift + F(origin), v + swell, octaves)
    return total


def valley_fog(view, far, turn=0.0, wind=0.0, density=1.5, falloff=3.2, floor=.62, swell=.30, patches=.9):
    """Fog that fills the valleys and whose upper surface rolls with the wind.

    Returns its transmittance and the relative brightness of its billows. Same integral as in the
    terrain renderer, but evaluated per pixel from the distance of the ground, so an animation
    only pays for this part. `wind` is in km per loop.
    """
    height, width = far.shape
    focal = F(view.focal * width)
    ray = ((np.arange(width, dtype=F) + F(.5)) / width - F(.5)) / F(view.focal)
    tangent = ((view.horizon * height - np.arange(height, dtype=F) - F(.5)) / focal)[:, None]
    x, z = ray[None, :] * far, far
    surface = drifting(Noise(311), x * F(.42) + 5, z * F(.30) + 3, turn, wind * .42, 4)
    body = drifting(Noise(312), x * F(.55) + 9, z * F(.36) + 8, turn, wind * .55, 4)
    base = F(floor) + F(swell) * surface
    low = np.maximum(F(view.camera) + tangent * far - base, F(-1.2))
    high = F(view.camera) - base
    b = F(falloff)
    delta = low - high
    delta = np.where(np.abs(delta) < 1e-3, F(1e-3), delta)
    column = np.exp(-b * high) * (1 - np.exp(-b * delta)) / (b * delta)
    bank = np.clip(1 + F(patches * 2) * body, F(.10), None)
    through = np.exp(-far * np.sqrt(1 + ray[None, :] ** 2) * (F(density) * column * bank + F(view.haze)))
    return through, 1 + F(.55) * (surface + F(.6) * body)


def ground_distance(parts):
    """Distance per pixel; whatever is mostly sky lies behind everything."""
    far = parts["dist"] / np.maximum(parts["cover"], F(1e-3))
    return np.where(parts["cover"] > F(.02), far, F(90))


# --- mountains ---------------------------------------------------------------------------------

def alps():
    return range_map("alps", 11, .28, [
        (.52, .52, .10, 1.5), (.40, .60, .08, 1.0), (.66, .62, .10, 1.3), (.27, .66, .10, 1.2),
        (.83, .70, .10, 1.2), (.12, .60, .09, .9), (.45, .30, .05, .35), (.70, .32, .06, .35),
    ])


def nightfall(width, height, supersample=2):
    view = terrain.View(
        width, height, x=20.5, z=4.5, camera=1.35, horizon=.60, focal=1.25, far=36,
        sun=(.80, .42, .28), light=1.35, ambient=.08, snow_line=1.5, haze=.016, supersample=supersample)
    parts = terrain.render(alps(), EXTENT, view)
    x, y = grid(width, height)
    aspect = width / height
    mx, my = .715 * aspect, .205
    near_moon = np.exp(-((x - mx) / F(.75)) ** 2)
    t = np.clip(y / F(view.horizon), 0, 1)
    sky = F(.018) + F(.16) * t ** F(2.2) * (F(.55) + F(.75) * near_moon)
    sky += F(.080) * np.exp(-(((x - mx) / F(.42)) ** 2 + ((y - my) / F(.34)) ** 2))
    veil = Noise(23).fbm(x * F(1.3) + 4, y * F(6.5), 6)
    sky *= 1 + F(.55) * veil * smoothstep(.10, .55, y)
    sky += star_layer(width, height, 7, 2600, .035, .75) * (1 - smoothstep(.25, .52, y)) * F(.8)
    lit, disc = crescent(width, height, mx, my, .036, .62)
    sky += disc * F(.022) + lit * F(1.15)
    halo = glow(lit, height * .012) * F(.8) + glow(lit, height * .055) * F(2.2)
    far = ground_distance(parts)
    through, billows = valley_fog(view, far)
    parts["through"] = through * parts["cover"]
    mist = (F(.085) + F(.22) * smoothstep(1.5, 22, far)) * (F(.50) + F(.80) * near_moon)
    image = compose(parts, sky, mist * billows) + halo
    return shoulder(image * F(1.15)), dict(COOL, grain=1.6, seed=1)


def ridges(width, height, supersample=2):
    view = terrain.View(
        width, height, x=3.5, z=13.0, camera=1.60, heading=1.12, horizon=.47, focal=1.9, far=36,
        near=1.2, sun=(-.75, .34, .55), light=.85, ambient=.07, snow=.40, snow_line=1.9, haze=.034,
        supersample=supersample)
    parts = terrain.render(alps(), EXTENT, view)
    x, y = grid(width, height)
    t = np.clip(y / F(view.horizon), 0, 1)
    side = np.exp(-((x - F(.42)) / F(.95)) ** 2)
    sky = F(.045) + F(.36) * t ** F(1.8) * (F(.55) + F(.62) * side)
    sky *= 1 + F(.38) * Noise(31).fbm(x * F(.9), y * F(5), 6)
    far = ground_distance(parts)
    through, billows = valley_fog(view, far, density=1.0, falloff=2.5, floor=.72, swell=.34, patches=.8)
    parts["through"] = through * parts["cover"]
    mist = (F(.050) + F(.40) * smoothstep(1.5, 25, far)) * (F(.60) + F(.55) * side)
    return shoulder(compose(parts, sky, mist * billows) * F(1.12)), dict(NEUTRAL, grain=1.7, seed=2)


def dawn(width, height, supersample=2):
    view = terrain.View(
        width, height, x=34.5, z=6.0, camera=1.45, heading=-.62, horizon=.54, focal=1.45, far=36,
        sun=(-.55, .30, .78), light=.30, ambient=.16, rock=.55, snow=.95, snow_line=1.5,
        fog_floor=.70, fog_density=.60, fog_falloff=2.2, haze=.050, patches=.6, seed=17,
        supersample=supersample)
    parts = terrain.render(alps(), EXTENT, view)
    x, y = grid(width, height)
    t = np.clip(y / F(view.horizon), 0, 1)
    sx = F(.62)
    side = np.exp(-((x - sx) / F(.8)) ** 2)
    sky = F(.70) + F(.20) * t ** F(1.5) + F(.07) * side * t
    sky += F(.10) * np.exp(-(((x - sx) / F(.30)) ** 2 + ((y - F(.36)) / F(.22)) ** 2))
    sky *= 1 + F(.06) * Noise(43).fbm(x * F(1.0), y * F(5.5), 6)
    depth = smoothstep(1.0, 24, parts["dist"] / np.maximum(parts["cover"], F(1e-3)))
    mist = F(.66) + F(.25) * depth + F(.05) * side
    return shoulder(compose(parts, sky, mist), .88), dict(WARM, grain=1.4, seed=3)


# --- abstract ----------------------------------------------------------------------------------

def graphite(width, height, **_):
    """Overlapping sheets of brushed graphite, each bent like a shallow cylinder."""
    x, y = grid(width, height)
    noise, px = Noise(61), F(1 / height)
    image = F(.052) + F(.03) * (1 - y)
    # (height at x=0, slope, swell, frequency, phase, brightness, softness of the bend)
    sheets = ((.16, .10, .10, 1.5, .4, .115, .30), (.40, .02, .13, 1.25, 1.5, .155, .34),
              (.74, -.10, .12, 1.35, 2.6, .120, .30), (1.04, -.16, .09, 1.6, 3.9, .085, .24))
    for k, (top, slope, swell, freq, phase, level, soft) in enumerate(sheets):
        edge = top + slope * x + swell * np.sin(x * freq * 2 + phase)
        lean = slope + swell * freq * 2 * np.cos(x * freq * 2 + phase)
        stretch = 1 / np.sqrt(1 + lean * lean)
        d = (y - edge) * stretch                       # distance below the upper edge
        along = x * np.sqrt(1 + lean * lean)
        fine = sum(noise.gradient(along * a + 13 * k, d * b) * w
                   for a, b, w in ((5, 170, .40), (9, 390, .45), (16, 800, .40)))
        broad = noise.fbm(along * F(1.2) + 7 * k, d * F(9), 3)
        sheen = np.exp(-np.clip(d, 0, None) / F(soft)) * (F(.55) + F(.45) * np.cos(x * 2.2 - k * 1.1) ** 2)
        body = level * (F(.30) + sheen) * (1 + F(.16) * fine + F(.14) * broad)
        lip = np.exp(-np.clip(d, 0, None) / (2.2 * px)) * level * F(.85) * (F(.35) + F(.65) * sheen)
        inside = np.clip(d / px + F(.5), 0, 1)
        shadow = 1 - F(.62) * np.exp(-np.clip(-d, 0, None) / F(.055)) * (d < 0)
        image = image * shadow * (1 - inside) + (body + lip) * inside
    vignette = 1 - F(.28) * smoothstep(.55, 1.25, np.hypot(x - width / height / 2, (y - F(.45)) * F(1.25)))
    return shoulder(image * vignette * F(1.35)), dict(NEUTRAL, grain=1.2, seed=4)


def contours(width, height, **_):
    """A topographic sheet of the generated range, printed in gray on black."""
    world = blur(alps(), 7.0)
    size = world.shape[0]
    x, y = grid(width, height)
    angle, span = F(.42), F(.46)
    u, v = (x - width / height / 2) * span, (y - F(.5)) * span
    gx = (F(.50) + u * np.cos(angle) - v * np.sin(angle)) * (size - 1)
    gz = (F(.50) + u * np.sin(angle) + v * np.cos(angle)) * (size - 1)
    h = np.empty_like(x)
    for a in range(0, height, 240):
        h[a:a + 240] = terrain._cubic(world, gx[a:a + 240], gz[a:a + 240])
    dy, dx = np.gradient(h)
    slope = np.maximum(np.hypot(dx, dy), F(1e-7))
    scale = height / 2160

    def lines(step, thickness):
        phase = h / F(step)
        away = np.abs(phase - np.round(phase)) * F(step) / slope
        crowd = np.clip(F(step) / slope / F(7 * scale) - F(.35), 0, 1)   # fade before lines merge
        return np.clip(F(thickness * scale * .5 + .5) - away, 0, 1) * crowd

    high = smoothstep(.2, 3.0, h)
    relief = np.clip(F(.5) + (dx * F(.8) + dy * F(.6)) / scale * F(95), 0, 1)
    image = F(.020) + F(.026) * high + F(.034) * (relief - F(.35)) * (F(.4) + high)
    image += lines(.05, 1.6) * (F(.085) + F(.17) * high) + lines(.25, 3.0) * (F(.17) + F(.42) * high)
    far = np.hypot(x - width / height / 2, (y - F(.5)) * F(1.3))
    return np.clip(image * (1 - F(.60) * smoothstep(.35, 1.1, far)), 0, 1), dict(NEUTRAL, grain=1.1, seed=5)


# --- city, sea, space --------------------------------------------------------------------------

def skyline(width, height, **_):
    rng = np.random.default_rng(77)
    x, y = grid(width, height)
    aspect, s = width / height, height / 2160
    water = .775
    cloud = Noise(71).fbm(x * F(1.1), y * F(3.2), 6)
    lower = np.clip(y / F(water), 0, 1)
    centre = np.exp(-((x - F(aspect * .56)) / F(.75)) ** 2)
    sky = (F(.034) + F(.300) * lower ** F(2.1) * (F(.42) + F(.78) * centre)) * (1 + F(.75) * cloud)
    image, light = sky.copy(), np.zeros_like(sky)
    base = int(water * height)
    # Far to near: (fog, tallest, shortest, widths, window size, share of lit windows)
    layers = ((.74, .46, .18, (.020, .050), 0, 0), (.50, .50, .16, (.028, .065), 2.4, .060),
              (.27, .47, .12, (.040, .085), 3.4, .070), (.07, .33, .06, (.060, .120), 4.6, .060))
    for depth, (fog, tall, low, widths, pane, share) in enumerate(layers):
        left = -rng.random() * .05
        while left < aspect:
            wide = rng.uniform(*widths)
            bell = np.exp(-((left + wide / 2 - aspect * .56) / .62) ** 2)
            top = low + (tall - low) * (rng.random() ** 1.7) * (.30 + .90 * bell)
            x0, x1 = int(left * height), int((left + wide) * height)
            y0 = base - int(top * height)
            blocks = [(x0, x1, y0)]
            if rng.random() < .55:                      # set-back crown
                inset = int((x1 - x0) * rng.uniform(.12, .30))
                blocks.append((x0 + inset, x1 - inset, y0 - int(rng.uniform(.012, .045) * height)))
            if rng.random() < .30 and top > .22:        # mast
                mid, half = (x0 + x1) // 2, max(1, round(1.6 * s))
                blocks.append((mid - half, mid + half, blocks[-1][2] - int(rng.uniform(.03, .07) * height)))
            for a, b, c in blocks:
                a, b = max(0, a), min(width, b)
                if a < b:
                    body = F(.010 + .012 * rng.random())
                    haze = F(fog) + F(1 - fog) * F(.50) * smoothstep(.70, 1.04, y[c:base, a:b] / water)
                    image[c:base, a:b] = body * (1 - haze) + sky[c:base, a:b] * haze * F(.82)
            if pane:
                cw, ch = pane * s, pane * s * 1.45
                gap_x, gap_y = cw * 2.1, ch * 2.3
                cols = int((x1 - x0 - 2 * gap_x) / gap_x)
                floors = int((base - y0 - 2 * gap_y) / gap_y)
                if cols > 0 and floors > 0:
                    busy = rng.random(floors) ** 3 * 2.8       # some floors work late
                    lit = rng.random((floors, cols)) < share * (.35 + busy[:, None])
                    for f, c in zip(*np.nonzero(lit)):
                        wx, wy = x0 + gap_x * (1.2 + c), y0 + gap_y * (1.2 + f)
                        a, b = int(wx), int(wx + cw) + 1
                        if a >= 0 and b < width:
                            glare = rng.uniform(.22, 1) ** 1.9 * (1 - fog) * (1 - .45 * (wy / base) ** 6)
                            light[int(wy):int(wy + ch) + 1, a:b] = glare
            left += wide * rng.uniform(.80, 1.25)
        light *= F(.80) if depth < len(layers) - 1 else 1
        # Nearer towers hide the windows behind them.
        if depth < len(layers) - 1:
            image, light = image + light, np.zeros_like(light)
    image += light
    image += glow(np.maximum(image - F(.22), 0), 14 * s * 2) * F(1.1)
    image += glow(np.maximum(image - F(.22), 0), 90 * s, 8) * F(1.3)
    # Wet foreground: a mirrored, vertically smeared copy disturbed by ripples.
    rows = height - base
    depth = (np.arange(rows, dtype=F) + 1) / rows
    ripple = Noise(79).fbm(x[base:] * (9 / (F(.25) + depth[:, None])), F(38) * depth[:, None] ** F(.45), 4)
    source = np.clip(base - 1 - (np.arange(rows)[:, None] * F(1.75))
                     - ripple * F(70 * s) * (F(.3) + depth[:, None]), 0, base - 1)
    shift = ripple * F(22 * s) * (F(.2) + depth[:, None])
    sx = np.clip(np.arange(width)[None, :] + shift, 0, width - 1)
    mirrored = image[source.astype(np.int32), sx.astype(np.int32)]
    # Bright points draw long vertical trails on wet ground, the rest only blurs.
    trails = blur(np.maximum(mirrored - F(.30), 0), 2.2 * s, 120 * s) * F(9) * (F(.75) + F(.8) * ripple)
    mirrored = blur(mirrored, 1.6 * s, 22 * s) + np.clip(trails, 0, None)
    image[base:] = mirrored * (F(.80) - F(.42) * depth[:, None]) + F(.008)
    image[base - 1:base + 1] *= F(.6)
    # Rain: three depths of slanted streaks.
    for count, length, thick, power in ((5200, 46, 1.0, .030), (1700, 100, 1.5, .045), (330, 210, 2.6, .050)):
        image += _rain(width, height, rng, count, length * s, max(.8, thick * s), power)
    return shoulder(image * F(1.2)), dict(COOL, grain=1.5, seed=6)


def _rain(width, height, rng, count, length, thick, power):
    lean = .10
    out = np.zeros((height, width), F)
    xs, ys = rng.random(count) * width * 1.1, rng.random(count) * (height + length) - length
    for x0, y0, gain in zip(xs, ys, rng.uniform(.3, 1, count)):
        size = length * (.6 + .8 * gain)
        rows = np.arange(max(0, int(y0)), min(height, int(y0 + size)))
        if not len(rows):
            continue
        t = (rows - y0) / size
        centre = x0 - (rows - y0) * lean
        first = np.floor(centre - thick).astype(int)
        for k in range(int(2 * thick) + 2):
            col = first + k
            ok = (col >= 0) & (col < width)
            cover = np.clip(thick / 2 + .5 - np.abs(col + .5 - centre), 0, 1)
            out[rows[ok], col[ok]] += (cover * np.sin(np.pi * t) * gain * power)[ok].astype(F)
    return out


def tide(width, height, **_):
    """A crescent above the sea; the glitter comes from the statistics of wave slopes."""
    x, y = grid(width, height)
    aspect, horizon, focal = width / height, F(.565), F(1.35)
    mx, my, radius = F(.5 * aspect), F(.245), .050
    halo = np.sqrt((x - mx) ** 2 + (y - my) ** 2)

    def heaven(px, py):
        """Sky luminance at screen position (fractions of the height)."""
        t = np.clip(py / horizon, 0, 1)
        base = F(.014) + F(.125) * t ** F(2.6) * (F(.45) + F(.70) * np.exp(-((px - mx) / F(.62)) ** 2))
        d2 = (px - mx) ** 2 + ((py - my) * F(1.1)) ** 2
        return base + F(.060) * np.exp(-d2 / F(.050)) + F(.030) * np.exp(-d2 / F(.30))

    sky = heaven(x, y)
    bands = Noise(83).fbm(x * F(.9) + 2, y * F(9), 6)
    low = smoothstep(.30, .54, y)
    sky *= 1 + F(.80) * bands * low
    sky += star_layer(width, height, 13, 3000, .03, .7) * (1 - low) * smoothstep(.05, .22, halo) * F(.75)
    lit, disc = crescent(width, height, mx, my, radius, np.pi / 2 - .35, .83)
    sky += disc * F(.020) + lit * F(1.2)
    sky += glow(lit, height * .014) * F(.7) + glow(lit, height * .07) * F(2.6)

    # Sea plane seen from 3 m: world position of every pixel below the horizon.
    below = np.maximum(y - horizon, F(.25 / height))
    dist = 3 * focal / below
    side = (x - mx) * dist / focal
    foot = dist * dist / (3 * focal * height)          # metres covered by a pixel, in depth
    noise = Noise(89)
    sxx, szz, rough = 0.0, 0.0, F(.0007)
    # (wavelength m, crest elongation, slope, heading)
    for wave, long, steep, turn in ((46, 2.6, .050, .10), (19, 2.4, .075, -.18), (8.3, 2.2, .10, .25),
                                    (3.4, 2.0, .12, -.32), (1.5, 1.8, .13, .40), (.62, 1.6, .14, -.15),
                                    (.27, 1.5, .15, .30), (.12, 1.4, .15, -.45), (.055, 1.3, .13, .15)):
        c, s = F(np.cos(turn)), F(np.sin(turn))
        u, v = (side * c + dist * s) / F(wave * long), (dist * c - side * s) / F(wave)
        keep = np.clip(F(wave) / foot * F(.45) - F(.5), 0, 1)
        e = F(.06)
        a = noise.gradient(u, v)
        dz = (noise.gradient(u, v + e) - a) / e * F(steep * .75) * keep
        dx = (noise.gradient(u + e, v) - a) / e * F(steep * .75 / long) * keep
        szz, sxx = szz + dz * c + dx * s, sxx + dx * c - dz * s
        rough = rough + F(steep * steep * .16) * (1 - keep * keep)      # unresolved waves
    grazing = below / focal
    # Reflected direction of a facet, back on screen: a slope moves the mirrored point twice.
    lift = np.abs(grazing + 2 * szz)
    ry = horizon - np.clip(lift * focal, 0, horizon)
    rx = x + 2 * sxx * focal * F(.55)
    facing = np.clip(grazing + szz, F(.015), 1)
    fresnel = F(.03) + F(.97) * np.exp(F(-7.5) * facing)
    sea = heaven(rx, ry) * fresnel * F(.80)
    need_z = ((horizon - my) / focal - grazing) / 2 - szz
    need_x = (mx - x) / focal / 2 - sxx
    glitter = np.exp(-(need_z ** 2 + (need_x * F(1.25)) ** 2) / (2 * rough)) / np.sqrt(rough)
    sea += glitter * F(.036) * (F(.35) + fresnel)
    sea += F(.0045)
    blend = np.clip((y - horizon) * height + F(.5), 0, 1)
    haze = np.exp(-np.abs(y - horizon) / F(.012)) * F(.030) * np.exp(-((x - mx) / F(.7)) ** 2)
    image = sky * (1 - blend) + sea * blend + haze
    return shoulder(image * F(1.30), .70), dict(COOL, grain=1.6, seed=7)


def globe(width, height, cx, cy, radius, spin, tilt=-.38, roll=.30, line=1.5, meridians=36, parallels=18):
    """Wireframe sphere by analytic ray casting; returns (lines, limb glow, disc)."""
    x, y = grid(width, height)
    px = F(1 / height / radius)
    u, v = (x - F(cx)) / F(radius), -(y - F(cy)) / F(radius)
    r2 = u * u + v * v
    disc = np.clip((1 - np.sqrt(r2)) / px + F(.5), 0, 1)
    w = np.sqrt(np.clip(1 - r2, F(1e-6), None))
    out = np.zeros_like(x)
    cr, sr, ct, st = (F(f(a)) for a in (roll, tilt) for f in (np.cos, np.sin))
    for depth, gain in ((w, F(1)), (-w, F(.22))):
        a, b = u * cr + v * sr, -u * sr + v * cr
        b, c = b * ct - depth * st, b * st + depth * ct
        lat = np.arcsin(np.clip(b, -1, 1))
        lon = np.arctan2(a, c) + F(spin)
        ring = np.sqrt(np.clip(1 - b * b, F(1e-5), None))
        # Screen size of one radian shrinks towards the limb; measure it numerically.
        for angle, count, shrink in ((lon, meridians, ring), (lat, parallels, F(1))):
            phase = angle * F(count / (2 * np.pi))
            gy, gx = np.gradient(angle)
            gx = np.where(np.abs(gx) > 1, 0, gx)        # the seam of atan2
            gy = np.where(np.abs(gy) > 1, 0, gy)
            change = np.hypot(gx, gy) * F(count / (2 * np.pi)) + F(1e-7)
            away = np.abs(phase - np.round(phase)) / change
            fade = np.clip(F(.30) / change - F(.4), 0, 1)
            if angle is lon:
                fade = fade * smoothstep(.10, .24, ring)
            out += np.clip(F(line / 2 + .5) - away, 0, 1) * fade * gain * (F(.30) + F(.70) * np.abs(w))
    return out * disc, w, disc


def orbit_paths(width, height, cx, cy, radius, turn, scale):
    """Tilted circular orbits with one satellite each; returns (front, back) light."""
    x, y = grid(width, height)
    front, back = np.zeros_like(x), np.zeros_like(x)
    # (radius, inclination, node, start, revolutions per loop, dot size)
    for size, incline, node, start, laps, dot in (
            (1.34, 1.18, .30, .9, 1, 5.5), (1.62, 1.36, -.42, 3.6, -1, 4.2), (2.05, 1.27, .14, 5.1, 1, 6.5)):
        c, s = np.cos(node), np.sin(node)
        u, v = (x - F(cx)) / F(radius), -(y - F(cy)) / F(radius)
        a, b = u * F(c) + v * F(s), (-u * F(s) + v * F(c)) / F(np.cos(incline))
        r = np.sqrt(a * a + b * b)
        gy, gx = np.gradient(r)
        away = np.abs(r - F(size)) / (np.hypot(gx, gy) + F(1e-7))
        theta = np.arctan2(b, a)
        now = start + 2 * np.pi * laps * turn
        behind = np.mod((now - theta) * np.sign(laps), 2 * np.pi).astype(F)
        trail = F(.16) + F(.75) * np.exp(-behind / F(.9))
        ring = np.clip(F(1.5 * scale / 2 + .5) - away, 0, 1) * trail
        near = b < 0
        front += np.where(near, ring, 0)
        back += np.where(near, 0, ring)
        ox, oy = np.cos(now) * size, np.sin(now) * size * np.cos(incline)
        dx, dy = ox * c - oy * s, ox * s + oy * c
        d2 = ((x - F(cx + dx * radius)) ** 2 + (y - F(cy - dy * radius)) ** 2) * height ** 2
        spot = np.exp(-d2 / (2 * (dot * scale * .55) ** 2)) + F(.16) * np.exp(-d2 / (2 * (dot * scale * 4.5) ** 2))
        if np.sin(now) < 0:
            front += spot
        else:
            back += spot
    return front, back


def orbit_frame(width, height, turn, stars):
    """One moment of the orbit scene; `turn` in [0, 1) is the position in the loop."""
    aspect, scale = width / height, height / 2160
    cx, cy, radius = .5 * aspect, .52, .285
    lines, w, disc = globe(width, height, cx, cy, radius, 2 * np.pi * turn * 3 / 36,
                           line=max(1.0, 1.9 * scale))
    x, y = grid(width, height)
    u, v = (x - F(cx)) / F(radius), (y - F(cy)) / F(radius)
    r = np.hypot(u, v)
    light = np.clip(u * F(-.55) - v * F(.60) + np.where(r < 1, w, 0) * F(.40), -.2, 1)
    rim = np.exp(-np.abs(r - 1) / F(.012)) * F(.30) + np.exp(-np.clip(r - 1, 0, None) / F(.13)) * F(.085) * (r >= 1)
    rim = rim * (F(.18) + F(.95) * np.clip(-u * F(.65) - v * F(.75) + F(.25), 0, 1))
    body = disc * (F(.012) + F(.060) * np.clip(light, 0, 1) ** F(1.6))
    front, back = orbit_paths(width, height, cx, cy, radius, turn, scale)
    space = F(.020) + F(.030) * np.exp(-(((x - F(cx)) / F(.8)) ** 2 + ((y - F(cy)) / F(.5)) ** 2))
    image = (space + stars + back * F(.55)) * (1 - disc * F(.97))
    image += body + lines * (F(.10) + F(.62) * np.clip(light + F(.1), 0, 1)) + rim + front * F(.62)
    return shoulder(image, .72)


def orbit_stars(width, height):
    return star_layer(width, height, 29, 1500, .03, .55) * F(.75)


def orbit(width, height, **_):
    image = orbit_frame(width, height, .07, orbit_stars(width, height))
    return image, dict(NEUTRAL, grain=1.3, seed=8)


def starfield(width, height, **_):
    x, y = grid(width, height)
    aspect = width / height
    noise = Noise(97)
    angle = F(-.50)
    u, v = x - F(aspect * .52), y - F(.50)
    along, across = u * np.cos(angle) - v * np.sin(angle), u * np.sin(angle) + v * np.cos(angle)
    bend = across + F(.05) * np.sin(along * F(2.1) + F(.6))
    wx = noise.fbm(along * F(1.6), bend * F(3.2), 4)
    wy = noise.fbm(along * F(1.6) + 30, bend * F(3.2) + 10, 4)
    cloud = noise.fbm(along * F(2.2) + wx * F(.9), bend * F(4.6) + wy * F(.9) + 5, 7, .55)
    core = np.exp(-((along - F(.10)) / F(.55)) ** 2)
    band = np.exp(-(bend / (F(.115) + F(.075) * core)) ** 2)
    dust = noise.ridged(along * F(1.5) + wy * F(.7) + 11, bend * F(3.4) + wx * F(.7) + 3, 7, .55)
    lane = np.exp(-((bend + F(.018) + F(.05) * wx) / F(.060)) ** 2)
    absorb = np.exp(-F(3.4) * np.clip(dust - F(.20), 0, None) * (F(.30) + lane * F(1.5)))
    milk = band * (F(.55) + F(.75) * core) * np.clip(F(.80) + F(.95) * cloud, 0, None) * absorb
    base = F(.013) + F(.016) * np.exp(-((across) / F(.42)) ** 2)
    density = np.clip(F(.16) + F(.95) * band * absorb * (F(.5) + F(.6) * core), 0, 1)
    dustlike = star_layer(width, height, 101, 420000, .012, .20, 1.9, density)
    main = star_layer(width, height, 103, 15000, .035, .62, 1.6, np.clip(density + F(.25), 0, 1))
    bright = star_layer(width, height, 107, 150, .40, 1.5, 1.2)
    flare = glow(bright, height * .0030) * F(2.6) + glow(bright, height * .012) * F(3.6)
    image = base + milk * F(.155) + dustlike * F(.9) + main + bright + flare
    return shoulder(image * F(1.45), .70), dict(COOL, grain=1.5, seed=9)


STILLS = {
    "nightfall": nightfall, "ridges": ridges, "dawn": dawn, "graphite": graphite,
    "skyline": skyline, "contours": contours, "tide": tide, "orbit": orbit, "starfield": starfield,
}
