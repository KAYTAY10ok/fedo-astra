#!/usr/bin/env python3
"""Draw the previews that System Settings shows for the two Noctis global themes.

They are drawings of the layout, made from the rendered wallpapers and the colour schemes, so they
stay correct when one of those changes. Needs rsvg-convert, ImageMagick and the Inter font; run
wallpapers/build.py first.
"""
import base64
import configparser
import pathlib
import subprocess

HERE = pathlib.Path(__file__).resolve().parent
SHARE = HERE / "rootfs/usr/share"
WIDTH, HEIGHT = 1920, 1080

THEMES = {  # package: (colour scheme, wallpaper package)
    "org.noctis.desktop": ("Noctis", "Noctis"),
    "org.noctis.light.desktop": ("NoctisLight", "NoctisLight"),
}


def colours(scheme):
    parser = configparser.RawConfigParser(strict=False)
    parser.optionxform = str
    parser.read(SHARE / f"color-schemes/{scheme}.colors", encoding="utf-8")
    return lambda group, key: f"rgb({parser[f'Colors:{group}'][key]})"


def desktop(colour, wallpaper):
    window, view, header = (colour(g, "BackgroundNormal") for g in ("Window", "View", "Header"))
    text, muted = colour("Window", "ForegroundNormal"), colour("Window", "ForegroundInactive")
    accent, button = colour("Selection", "BackgroundNormal"), colour("Button", "BackgroundNormal")
    picture = base64.b64encode(wallpaper).decode()
    rows = "".join(
        f'<rect x="{x}" y="{y}" width="150" height="110" rx="10" fill="{muted}" opacity=".22"/>'
        f'<rect x="{x + 25}" y="{y + 130}" width="100" height="10" rx="5" fill="{muted}" opacity=".55"/>'
        for y in (355, 555) for x in (800, 990, 1180, 1370))
    places = "".join(
        f'<rect x="440" y="{y}" width="{w}" height="10" rx="5" fill="{muted}" opacity=".7"/>'
        for y, w in ((420, 130), (470, 96), (520, 150), (570, 110), (620, 124)))
    dock = "".join(
        f'<rect x="{x}" y="985" width="56" height="56" rx="14" fill="{button}"/>'
        f'<circle cx="{x + 28}" cy="1013" r="{r}" fill="none" stroke="{text}" stroke-width="4"/>'
        for x, r in ((822, 14), (894, 10), (966, 14), (1038, 10)))
    return f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"
 viewBox="0 0 {WIDTH} {HEIGHT}" font-family="Inter" font-size="19">
<defs><filter id="s" x="-20%" y="-20%" width="140%" height="150%">
<feGaussianBlur in="SourceAlpha" stdDeviation="26"/><feOffset dy="18"/>
<feComponentTransfer><feFuncA type="linear" slope=".45"/></feComponentTransfer>
<feMerge><feMergeNode/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>
<image width="{WIDTH}" height="{HEIGHT}" xlink:href="data:image/jpeg;base64,{picture}"/>
<rect width="{WIDTH}" height="40" fill="{window}" opacity=".92"/>
<circle cx="28" cy="20" r="9" fill="none" stroke="{text}" stroke-width="3"/>
<rect x="60" y="11" width="30" height="18" rx="4" fill="{accent}"/>
<rect x="96" y="11" width="30" height="18" rx="4" fill="{button}"/>
<rect x="132" y="11" width="30" height="18" rx="4" fill="{button}"/>
<rect x="168" y="11" width="30" height="18" rx="4" fill="{button}"/>
<text x="960" y="27" text-anchor="middle" font-weight="600" fill="{text}">21:45</text>
<circle cx="1890" cy="20" r="6" fill="{text}"/><circle cx="1864" cy="20" r="6" fill="{muted}"/>
<circle cx="1838" cy="20" r="6" fill="{muted}"/>
<g transform="translate(-230 60)"><g filter="url(#s)">
<path d="M400 244a14 14 0 0 1 14-14h1146a14 14 0 0 1 14 14v36H400z" fill="{header}"/>
<path d="M400 280h350v560H414a14 14 0 0 1-14-14z" fill="{window}"/>
<path d="M750 280h824v546a14 14 0 0 1-14 14H750z" fill="{view}"/></g>
<g stroke="{muted}" stroke-width="2.6" stroke-linecap="round" fill="none">
<path d="M424 249l12 12m0-12l-12 12M456 251l6 6 6-6M488 259l6-6 6 6"/></g>
<text x="987" y="262" text-anchor="middle" font-weight="600" fill="{text}">Dolphin</text>
<rect x="420" y="316" width="310" height="44" rx="8" fill="{accent}"/>
<rect x="440" y="333" width="120" height="10" rx="5" fill="{colour('Selection', 'ForegroundNormal')}"/>
{places}{rows}</g>
<rect x="804" y="968" width="308" height="90" rx="22" fill="{window}" opacity=".92"/>{dock}</svg>"""


def run(*command, data=None):
    return subprocess.run([str(part) for part in command], input=data, check=True, capture_output=True).stdout


def main():
    for package, (scheme, wallpaper) in THEMES.items():
        target = SHARE / f"plasma/look-and-feel/{package}/contents/previews"
        target.mkdir(parents=True, exist_ok=True)
        image = SHARE / f"wallpapers/{wallpaper}/contents/images/3840x2160.png"
        jpeg = run("magick", image, "-resize", f"{WIDTH}x", "-quality", "92", "jpg:-")
        full = run("rsvg-convert", "-w", WIDTH, data=desktop(colours(scheme), jpeg).encode())
        run("magick", "png:-", "-strip", "-quality", "88", target / "fullscreenpreview.jpg", data=full)
        run("magick", "png:-", "-strip", "-resize", "600x", target / "preview.png", data=full)
        splash = SHARE / f"plasma/look-and-feel/{package}/contents/splash/images/noctis-mark.svg"
        if splash.exists():
            mark = run("rsvg-convert", "-w", "60", splash)
            run("magick", "-size", "600x337", "xc:black", "png:-", "-gravity", "center", "-composite", "-strip",
                target / "splash.png", data=mark)
        print(f"{package}: {sum(f.stat().st_size for f in target.iterdir()) // 1024} KiB")


if __name__ == "__main__":
    main()
