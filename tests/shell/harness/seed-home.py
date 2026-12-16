"""Creates a disposable HOME and NOCTIS_PREFIX: profiles, palette, wallpapers, branding."""
import json, math, pathlib, random, struct, subprocess, sys, zlib

work, profile = pathlib.Path(sys.argv[1]), sys.argv[2]
home, share, etc = work / "home", work / "prefix/usr/share/noctis", work / "prefix/etc/noctis"
repo = pathlib.Path(__file__).resolve().parents[3]
for d in (share / "wallpapers", share / "profiles/graphics", etc, work / "prefix/run/noctis", home / ".config/noctis/generated/shell",
          home / ".config/noctis/generated/theme", home / "Images", home / "Téléchargements", home / ".config/hypr"):
    d.mkdir(parents=True, exist_ok=True)


def png(path, w, h, rows):
    raw = b"".join(b"\0" + bytes(r) for r in rows)
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def ridge(seed, w, base, amp):
    rnd = random.Random(seed)
    waves = [(rnd.uniform(1, 2 ** k * 1.6), rnd.uniform(0, 6.3), amp / 2 ** k) for k in range(7)]
    return [base - sum(a * abs(math.sin(f * x / w * math.pi + p)) for f, p, a in waves) for x in range(w)]


def mountains(path, sky_top, sky_low, far, near, seed, w=960, h=540):
    cached = pathlib.Path("/var/tmp/noctis-shell-tests") / path.name
    if cached.exists():
        path.write_bytes(cached.read_bytes())
        return
    layers = [(ridge(seed + i, w, h * (0.78 + 0.09 * i), h * (0.34 - 0.07 * i)), i / 3) for i in range(4)]
    mix = lambda a, b, t: tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))
    rows = []
    for y in range(h):
        sky = mix(sky_top, sky_low, (y / h) ** 1.4)
        row = bytearray()
        for x in range(w):
            c = sky
            for heights, depth in layers:
                if y > heights[x]:
                    c = mix(mix(far, near, depth), sky_low, max(0.0, 0.45 - (y - heights[x]) / h * 1.8) * (1 - depth))
            row += bytes(c)
        rows.append(row)
    png(path, w, h, rows)
    cached.parent.mkdir(exist_ok=True)
    cached.write_bytes(path.read_bytes())


mountains(share / "wallpapers/noctis-nightfall.png", (18, 18, 24), (96, 96, 112), (62, 62, 74), (6, 6, 9), 3)
mountains(share / "wallpapers/noctis-ardoise.png", (40, 52, 66), (150, 165, 180), (80, 98, 116), (14, 20, 28), 11)
mountains(share / "wallpapers/noctis-braise.png", (44, 18, 24), (214, 120, 78), (120, 56, 50), (20, 8, 12), 23)
mountains(share / "wallpapers/noctis-foret.png", (14, 32, 28), (120, 160, 130), (48, 88, 70), (6, 18, 14), 31)
mountains(share / "wallpapers/noctis-brume.png", (214, 214, 220), (246, 246, 248), (176, 176, 186), (92, 92, 102), 47)
mountains(share / "wallpapers/noctis-violet.png", (34, 18, 58), (170, 120, 190), (90, 56, 120), (16, 8, 28), 59)
(work / "wallpaper.png").write_bytes((share / "wallpapers/noctis-nightfall.png").read_bytes())

names = {"cinematic": "Cinematic Cyberpunk", "mono": "Mono", "freeform": "Libre", "dev": "Développement",
         "minimal-dark": "Minimal sombre", "minimal-light": "Minimal clair", "performance": "Performance"}
text = {"cinematic": "Flou profond, barres flottantes et animations amples.", "mono": "Noir, blanc et gris : tuiles translucides et bordures fines.",
        "freeform": "Fenêtres flottantes, dock permanent.", "dev": "Disposition maître, barre fixe, peu de distractions.",
        "minimal-dark": "L'essentiel sur fond sombre.", "minimal-light": "L'essentiel sur fond clair.", "performance": "Aucun effet, rafraîchissement réduit."}
for pid, name in names.items():
    perf, light = pid == "performance", pid == "minimal-light"
    minimal = pid.startswith("minimal")
    doc = {"schema": 1, "id": pid, "name": name, "description": text[pid], "extends": None,
           "hyprland": {"layout": "master" if pid == "dev" else "dwindle", "gaps_in": 0 if perf else 6, "gaps_out": 0 if perf else 14, "border_size": 1, "rounding": 0 if perf else 8,
                        "active_opacity": 1.0 if perf else 0.92, "inactive_opacity": 1.0 if perf else 0.75, "fullscreen_opacity": 1.0,
                        "blur": {"enabled": not perf, "size": 7, "passes": 3, "noise": 0.02, "contrast": 1.0, "brightness": 0.9, "vibrancy": 0.15},
                        "shadow": {"enabled": not perf, "range": 18, "render_power": 3}, "animations": "off" if perf else "cinematic",
                        "dim_inactive": False, "float_by_default": pid == "freeform"},
           "shell": {"bar": {"enabled": True, "style": "minimal" if minimal or perf else "fixed" if pid == "dev" else "floating", "position": "top", "autohide": False},
                     "dock": {"enabled": True, "autohide": pid not in ("freeform", "mono"), "size": 48, "position": "bottom"},
                     "widgets": [] if perf or minimal else [
                         {"id": "clock-big", "enabled": True, "monitor": "*", "x": 0.69, "y": 0.09, "w": 0.28, "h": 0.22, "config": {}},
                         {"id": "cava", "enabled": True, "monitor": "*", "x": 0.69, "y": 0.34, "w": 0.28, "h": 0.2, "config": {}}],
                     "animations": not perf, "monitor_refresh_ms": 4000 if perf else 1000},
           "wallpaper": {"path": str(share / "wallpapers/noctis-nightfall.png"), "fps_limit": 30, "pause_when_covered": True},
           "theme": {"scheme": "light" if light else "dark", "palette": "mono", "accent": "#d8d8d8"},
           "session": {"layout_preset": "fibonacci-terminals", "autostart": []}}
    (share / f"profiles/graphics/{pid}.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1))

logo = next(iter(sorted((repo / "branding").rglob("*mark*.svg"))), None)
(share / "branding").mkdir(exist_ok=True)
mark = share / "branding/noctis-mark.svg"
mark.write_bytes(logo.read_bytes() if logo else b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><path d="M44 46A20 20 0 1 1 34 13a16 16 0 1 0 10 33z" fill="#ededed"/></svg>')
(etc / "branding.conf").write_text(f'NAME="Noctis"\nTAGLINE="Fedora, after dark"\nLOGO_SVG={mark}\nACCENT="#d8d8d8"\n')
(home / ".config/noctis/shell").mkdir(exist_ok=True)
(home / ".config/noctis/shell/prefs.json").write_text(json.dumps({"welcomeDone": True}))
(home / ".config/hypr/user.lua").write_text('-- Vos réglages personnels\nhl.bind("SUPER + F12", hl.dsp.exec_cmd("kitty"))\n')
subprocess.run([str(work / "bin/noctis"), "profile", "apply", profile, "--json"], check=True, stdout=subprocess.DEVNULL,
               env={"HOME": str(home), "NOCTIS_PREFIX": str(work / "prefix"), "PATH": "/usr/bin"})
subprocess.run([str(work / "bin/noctis"), "status", "--json"], check=True, stdout=subprocess.DEVNULL,
               env={"HOME": str(home), "NOCTIS_PREFIX": str(work / "prefix"), "PATH": "/usr/bin"})
