"""Colour arithmetic: WCAG contrast and lightness changes in OKLab."""
import math
import re


def parse(value):
    if not isinstance(value, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
        raise ValueError(f"not a #rrggbb colour: {value!r}")
    return tuple(int(value[i:i + 2], 16) for i in (1, 3, 5))


def render(rgb):
    return "#" + "".join(f"{min(255, max(0, round(channel))):02x}" for channel in rgb)


def _linear(channel):
    channel /= 255
    return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4


def _gamma(channel):
    channel = min(1.0, max(0.0, channel))
    return 255 * (12.92 * channel if channel <= 0.0031308 else 1.055 * channel ** (1 / 2.4) - 0.055)


def luminance(value):
    red, green, blue = map(_linear, parse(value))
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(first, second):
    """WCAG 2 contrast ratio, from 1 to 21."""
    high, low = sorted((luminance(first), luminance(second)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def to_oklab(value):
    red, green, blue = map(_linear, parse(value))
    long = math.cbrt(0.4122214708 * red + 0.5363325363 * green + 0.0514459929 * blue)
    medium = math.cbrt(0.2119034982 * red + 0.6806995451 * green + 0.1073969566 * blue)
    short = math.cbrt(0.0883024619 * red + 0.2817188376 * green + 0.6299787005 * blue)
    return (0.2104542553 * long + 0.7936177850 * medium - 0.0040720468 * short,
            1.9779984951 * long - 2.4285922050 * medium + 0.4505937099 * short,
            0.0259040371 * long + 0.7827717662 * medium - 0.8086757660 * short)


def from_oklab(lightness, a, b):
    long = (lightness + 0.3963377774 * a + 0.2158037573 * b) ** 3
    medium = (lightness - 0.1055613458 * a - 0.0638541728 * b) ** 3
    short = (lightness - 0.0894841775 * a - 1.2914855480 * b) ** 3
    return render(map(_gamma, (4.0767416621 * long - 3.3077115913 * medium + 0.2309699292 * short,
                               -1.2684380046 * long + 2.6097574011 * medium - 0.3413193965 * short,
                               -0.0041960863 * long - 0.7034186147 * medium + 1.7076147010 * short)))


def chroma(value):
    _, a, b = to_oklab(value)
    return math.hypot(a, b)


def mix(first, second, amount):
    """Move first towards second by amount (0 to 1)."""
    return from_oklab(*(x + (y - x) * amount for x, y in zip(to_oklab(first), to_oklab(second))))


def ensure(value, background, minimum):
    """Change the lightness of value, as little as possible, until it reaches the contrast ratio."""
    if contrast(value, background) >= minimum:
        return value
    lightness, a, b = to_oklab(value)
    best = "#ffffff" if contrast("#ffffff", background) >= contrast("#000000", background) else "#000000"
    target = 1.0 if best == "#ffffff" else 0.0
    low, high, answer = 0.0, 1.0, best
    for _ in range(24):
        middle = (low + high) / 2
        # Colour fades out near black and white, otherwise the gamut clips and the hue shifts.
        keep = 1 - middle ** 3
        candidate = from_oklab(lightness + (target - lightness) * middle, a * keep, b * keep)
        if contrast(candidate, background) >= minimum:
            answer, high = candidate, middle
        else:
            low = middle
    return answer


def readable_on(background, dark="#0b0b0c", light="#f7f7f8"):
    return max((dark, light), key=lambda option: contrast(option, background))
