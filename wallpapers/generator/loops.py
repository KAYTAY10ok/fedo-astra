"""The animated wallpapers. Loops are seamless by construction: every motion has the loop as period."""
import subprocess

import numpy as np

from . import scenes, terrain
from .noise import F, Noise, smoothstep
from .raster import glow, grid, parallel, shoulder

_SCENE = {}


# --- encoding ----------------------------------------------------------------------------------

def encode_webm(frame, frames, width, height, fps, target, tint, crf):
    """VP9 profile 2: ten bits are what keeps dark gradients free of banding after compression.

    `frame(index)` returns one image in [0, 1]; `tint` is the constant (Cb, Cr) offset in 10-bit
    units that gives the video the tone of the matching stills.
    """
    command = [
        "ffmpeg", "-nostdin", "-loglevel", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "yuv420p10le", "-s", f"{width}x{height}", "-r", str(fps), "-i", "-",
        "-c:v", "libvpx-vp9", "-profile:v", "2", "-pix_fmt", "yuv420p10le", "-b:v", "0", "-crf", str(crf),
        "-deadline", "good", "-cpu-used", "2", "-row-mt", "1", "-tile-columns", "2", "-threads", "6",
        "-g", "150", "-lag-in-frames", "25", "-auto-alt-ref", "1",
        "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-fflags", "+bitexact", "-flags:v", "+bitexact", "-map_metadata", "-1", str(target),
    ]
    chroma = b"".join(
        np.full((height // 2, width // 2), 512 + offset, "<u2").tobytes() for offset in tint)
    with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
        for start in range(0, frames, 30):
            for luma in parallel(_Luma(frame), range(start, min(start + 30, frames))):
                encoder.stdin.write(luma)
                encoder.stdin.write(chroma)
        encoder.stdin.close()
        if encoder.wait():
            raise RuntimeError(f"ffmpeg failed on {target}")


class _Luma:
    """Picklable adapter: image -> limited-range 10-bit luma plane."""

    def __init__(self, frame):
        self.frame = frame

    def __call__(self, index):
        image = self.frame(index)
        noise = np.random.default_rng(1).random(image.shape, F)     # same dither in every frame
        return (64 + 876 * np.clip(image, 0, 1) + noise).astype("<u2").tobytes()


# --- mist --------------------------------------------------------------------------------------

MIST_FRAMES, MIST_FPS = 384, 30


def mist_setup(width, height):
    view = terrain.View(
        width, height, x=20.0, z=36.0, camera=1.70, heading=3.14, horizon=.44, focal=1.35, far=36,
        sun=(-.80, .40, .35), light=1.30, ambient=.08, snow_line=1.6, haze=.018)
    parts = terrain.render(scenes.alps(), scenes.EXTENT, view)
    x, y = grid(width, height)
    mx, my = F(.31 * width / height), F(.17)
    moon = np.exp(-((x - mx) / F(.80)) ** 2)
    t = np.clip(y / F(view.horizon), 0, 1)
    sky = F(.016) + F(.15) * t ** F(2.0) * (F(.50) + F(.75) * moon)
    sky += F(.085) * np.exp(-(((x - mx) / F(.46)) ** 2 + ((y - my) / F(.36)) ** 2))
    lit, disc = scenes.crescent(width, height, mx, my, .034, np.pi - .62)
    sky += scenes.star_layer(width, height, 19, 1900, .035, .7) * (1 - smoothstep(.14, .36, y)) * F(.75)
    sky += disc * F(.020) + lit * F(1.1)
    halo = glow(lit, height * .012) * F(.8) + glow(lit, height * .055) * F(2.0)
    far = scenes.ground_distance(parts)
    glowing = (F(.080) + F(.21) * smoothstep(1.5, 22, far)) * (F(.50) + F(.80) * moon)
    _SCENE.update(view=view, parts=parts, sky=sky, halo=halo, far=far, glowing=glowing)


def mist_frame(index):
    s = _SCENE
    through, billows = scenes.valley_fog(s["view"], s["far"], index / MIST_FRAMES, wind=1.5,
                                         density=1.7, floor=.70, swell=.42, patches=1.1)
    parts = dict(s["parts"], through=through * s["parts"]["cover"])
    return shoulder((scenes.compose(parts, s["sky"], s["glowing"] * billows) + s["halo"]) * F(1.15))


def mist(target, width=1920, height=1080):
    mist_setup(width, height)
    encode_webm(mist_frame, MIST_FRAMES, width, height, MIST_FPS, target, (6, -2), 27)


# --- orbit -------------------------------------------------------------------------------------

ORBIT_FRAMES, ORBIT_FPS = 450, 30


def orbit_setup(width, height):
    _SCENE.update(width=width, height=height, stars=scenes.orbit_stars(width, height))


def orbit_frame(index):
    s = _SCENE
    return scenes.orbit_frame(s["width"], s["height"], index / ORBIT_FRAMES, s["stars"])


def orbit(target, width=1920, height=1080):
    orbit_setup(width, height)
    encode_webm(orbit_frame, ORBIT_FRAMES, width, height, ORBIT_FPS, target, (1, 0), 28)


# --- pixel snow (GIF) --------------------------------------------------------------------------

PIXEL_FRAMES, PIXEL_DELAY = 40, 10          # hundredths of a second
PIXEL_SHADES = (6, 18, 32, 50, 76, 112, 164, 232)


def _bayer(order):
    m = np.zeros((1, 1))
    for _ in range(order):
        m = np.block([[4 * m, 4 * m + 2], [4 * m + 3, 4 * m + 1]])
    return ((m + .5) / m.size).astype(F)


def snow(target, width=480, height=270):
    """Nightfall as pixel art: eight grays, ordered dithering, snow and breathing stars."""
    image, _ = scenes.nightfall(width * 4, height * 4, supersample=1)
    base = image.reshape(height, 4, width, 4).mean((1, 3))
    base = np.clip(base * F(1.35), 0, 1)
    rng = np.random.default_rng(303)
    shades = np.array(PIXEL_SHADES, F) / 255
    matrix = np.tile(_bayer(3), (height // 8 + 1, width // 8 + 1))[:height, :width]
    flakes = []
    # (count, fall in pixels per loop, sway, shade, size)
    for count, fall, sway, shade, size in ((150, 60, 3, 4, 1), (80, 100, 5, 5, 1), (34, 160, 8, 6, 2)):
        flakes.append((rng.random((count, 4)), fall, sway, shade, size))
    stars = [(int(a * height * .42), int(b * width), c) for a, b, c in rng.random((46, 3))]
    frames = []
    for index in range(PIXEL_FRAMES):
        turn = index / PIXEL_FRAMES
        level = np.searchsorted(shades, base, side="right") - 1
        level = np.clip(level, 0, len(shades) - 2)
        low, high = shades[level], shades[level + 1]
        tone = level + ((base - low) / (high - low) > matrix)
        for row, col, seed in stars:
            if base[row, col] < .12:
                beat = np.sin(2 * np.pi * (turn * (1 + int(seed * 3)) + seed * 7))
                tone[row, col] = 3 + int(seed * 3) + (beat > .25)
        for seeds, fall, sway, shade, size in flakes:
            for a, b, c, d in seeds:
                life = (turn + c) % 1
                if life < .06 or life > .94:
                    continue                                    # reappears elsewhere unnoticed
                row = int(a * (height + fall) - fall + life * fall)
                col = int(b * width + sway * np.sin(2 * np.pi * (turn + d)) - life * fall * .25) % width
                if 0 <= row < height - size:
                    tone[row:row + size, col:col + size] = shade - (life < .14 or life > .86)
        frames.append(np.round(shades[tone] * 255).astype(np.uint8))
    command = [
        "ffmpeg", "-nostdin", "-loglevel", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{width}x{height}", "-r", str(100 / PIXEL_DELAY), "-i", "-",
        "-filter_complex", "split[a][b];[a]palettegen=max_colors=16:reserve_transparent=1[p];"
                           "[b][p]paletteuse=dither=none:diff_mode=rectangle",
        "-fflags", "+bitexact", "-flags:v", "+bitexact", "-loop", "0", str(target),
    ]
    subprocess.run(command, input=b"".join(f.tobytes() for f in frames), check=True)


LOOPS = {"mist": (mist, "webm"), "orbit": (orbit, "webm"), "snow": (snow, "gif")}
