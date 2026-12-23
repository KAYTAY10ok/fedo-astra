# Noctis — integration contracts

This file is the single source of truth that every component follows. If code and this
file disagree, fix one of them in the same commit.

Noctis is a **Fedora Remix**: an ordinary Fedora 45 installation (DNF5, systemd, SELinux
enforcing, Fedora kernel, Fedora signing keys) plus a payload of configuration, themes and
tools. It is not a fork: `/etc/os-release`, `fedora-release` and Fedora repositories stay
untouched, and `dnf system-upgrade` keeps working.

## 1. Names and identity

| Item | Value |
| --- | --- |
| Project / default display name | `Noctis` (user-changeable, see `branding.conf`) |
| CLI | `/usr/bin/noctis` (name never changes when the display name changes) |
| Python package | `/usr/lib/noctis/python/noctis/` (stdlib only) |
| Root helper | `/usr/libexec/noctis/noctis-helper` (only via `pkexec`, polkit actions `org.noctis.*`) |
| Read-only assets | `/usr/share/noctis/` |
| System config | `/etc/noctis/` |
| System state | `/var/lib/noctis/`, runtime `/run/noctis/` |
| User config | `~/.config/noctis/` |
| User generated files | `~/.config/noctis/generated/` (Noctis owns these; users never edit them) |
| User state/cache | `~/.local/state/noctis/`, `~/.cache/noctis/` |

`/etc/noctis/branding.conf` (shell-style `KEY=value`, also parsed by Python):

```
NAME="Noctis"
TAGLINE="Fedora, after dark"
LOGO_SVG=/usr/share/noctis/branding/noctis-mark.svg
ACCENT="#d8d8d8"
```

`noctis brand set-name "X"` updates it and regenerates the consumers (GRUB menu title, Plymouth
text, fastfetch, hyprlock greeting, login theme). Fedora's own identity files are never edited.

## 2. File ownership — user edits are never overwritten

Hyprland 0.57 is configured in **Lua** (`~/.config/hypr/hyprland.lua`, global `hl`), not in
hyprlang. API reference: `/usr/share/hypr/stubs/hl.meta.lua`.

* Read-only defaults live under `/usr/share/noctis` and are replaced by updates.
* `~/.config/hypr/hyprland.lua` is created **once** from `/etc/skel` and only contains
  `dofile("/usr/share/noctis/hypr/init.lua")`. `init.lua` loads, in order:
  1. `/usr/share/noctis/hypr/base/*.lua` (explicit list: env, input, look, animations, rules, binds, autostart)
  2. `~/.config/noctis/generated/hypr/profile.lua` — **data only**: `return { ... }`, applied by `base/profile.lua`
  3. `~/.config/noctis/generated/hypr/colors.lua` — data only
  4. `~/.config/hypr/user.lua` — the user's overrides, loaded last, never written by Noctis
  Each optional file is loaded through `pcall` so a broken file can never prevent login.
* Same include pattern for kitty (`include`), btop, cava, fastfetch.
* Every generator writes to a temp file, validates, then renames atomically. The previous
  generation is kept in `~/.local/state/noctis/rollback/<timestamp>/` (last 10).
* `noctis config reset <component>` regenerates defaults; it never touches `user.lua`.

## 3. CLI contract (`noctis`)

All subcommands accept `--json` (machine output on stdout, one JSON document) and return
exit code 0 on success, 1 on failure, 2 on usage error, 3 when an authorisation was refused.
The Quickshell UI only talks to the system through this CLI (or Hyprland IPC for window
state), so everything the UI can do is scriptable and testable.

```
noctis status                                  # summary used by bar indicators
noctis profile list | current | apply <id> | rollback | new <id> --from <id> | delete <id>
noctis profile export <id> <file.noctisprofile> | import <file> | set <id> <key> <json> | rename <id> <name>
noctis security list | current | apply daily|secure-network|lockdown
noctis net kill | restore | status             # emergency cut (all links + radios)
noctis vpn list | up <name> | down | killswitch on|off | status
noctis wallpaper set <path> [--monitor NAME] [--profile ID] | next | list | pause | resume | status | settings
noctis theme show | set-palette | set-icons | set-fonts | reset
noctis theme from-wallpaper [<path>] | set-scheme dark|light | set-accent <hex>
noctis edition list | current | apply standard|lite
noctis boot mode cinematic|performance | status
noctis boot menu --timeout N --default fedora|windows|saved
noctis brand set-name <name> | set-logo <svg> | set-avatar <image>
noctis module list | info <id> | install <id> | remove <id>
noctis backup snapshot <desc> | list [--admin] | config | restore-config <id> | restore-snapshot <N> | external <target>
noctis update check | apply [--offline] | status | auto [on|off]
noctis doctor                                  # security / privacy / health checks
noctis config validate | reset <component>
noctis session prepare | start | menu | tiles       # called by the Hyprland session
noctis capture ... | welcome status|done
```

`theme --json` also returns the colour tokens under `tokens`: the token `ok` collides with the `ok` of the answer.

Privileged actions are executed by `noctis-helper <verb> ...` through `pkexec`. The helper
accepts a fixed allow-list of verbs and validates every argument; it never runs a shell.

## 4. Graphics profiles

* Built-in: `/usr/share/noctis/profiles/graphics/<id>.json`
  ids: `cinematic` (default), `mono`, `freeform`, `dev`, `minimal-dark`, `minimal-light`,
  `performance`.
* User: `~/.config/noctis/profiles/<id>.json` (same schema, may `"extends": "<id>"`).
* Active profile id: `~/.config/noctis/state.json` → `{"graphics_profile": "cinematic", ...}`.
* `layout` is one of `dwindle` (Fibonacci spiral), `master`, `scrolling`, `monocle`.

Schema (all keys optional except `id`, `name`, `schema`):

```json
{
  "schema": 1,
  "id": "cinematic",
  "name": "Cinematic Cyberpunk",
  "description": "...",
  "extends": null,
  "hyprland": {
    "layout": "dwindle",
    "gaps_in": 6, "gaps_out": 14, "border_size": 1,
    "rounding": 8,
    "active_opacity": 0.92, "inactive_opacity": 0.75, "fullscreen_opacity": 1.0,
    "blur": {"enabled": true, "size": 7, "passes": 3, "noise": 0.02, "contrast": 1.0, "brightness": 0.9, "vibrancy": 0.15},
    "shadow": {"enabled": true, "range": 18, "render_power": 3},
    "animations": "cinematic",
    "dim_inactive": false,
    "float_by_default": false
  },
  "shell": {
    "bar": {"enabled": true, "style": "floating", "position": "top", "autohide": false},
    "dock": {"enabled": true, "autohide": true, "size": 48, "position": "bottom"},
    "widgets": [{"id": "clock-big", "enabled": true, "monitor": "*", "x": 0.70, "y": 0.08, "w": 0.25, "h": 0.15, "config": {}}],
    "animations": true,
    "monitor_refresh_ms": 1000
  },
  "wallpaper": {"path": "/usr/share/noctis/wallpapers/noctis-nightfall.png", "fps_limit": 30, "pause_when_covered": true},
  "theme": {"scheme": "dark", "palette": "mono", "accent": "#d8d8d8"},
  "session": {"layout_preset": "fibonacci-terminals", "autostart": []}
}
```

`animations` names map to files in `/usr/share/noctis/hypr/animations/<name>.lua`
(`cinematic`, `smooth`, `snappy`, `minimal`, `off`).
`noctis profile apply` renders `~/.config/noctis/generated/hypr/profile.lua`,
validates it (`Hyprland --verify-config -c <temp tree>`; needs `XDG_RUNTIME_DIR` and a non-root
user; prints `config ok`), swaps it in, runs `hyprctl reload`
(open windows are preserved), writes `~/.config/noctis/generated/shell/state.json` (the shell
watches it), switches wallpaper/theme if they changed, and records a rollback point.
The `performance` profile never touches security settings.

## 5. Security profiles

System-wide, independent from graphics profiles, applied by `noctis-helper` as root.
Ids: `daily`, `secure-network`, `lockdown`. Definitions:
`/usr/share/noctis/profiles/security/<id>.json`; current id in `/etc/noctis/security.conf`
(`PROFILE=daily`); live state for indicators in `/run/noctis/security-state.json`
(world-readable, written by the helper):

```json
{"profile": "daily", "selinux": "enforcing", "firewall": "running", "panic": false,
 "vpn": {"active": false, "name": null, "killswitch": false},
 "network_cut": false, "usbguard": "off", "updated": "2026-12-14T15:00:00Z"}
```

It may also contain `degraded` (Noctis packet filter tables that are missing) and `blocked_connections`.

Leaving `lockdown` requires administrator authentication (polkit `auth_admin`). Entering any
stricter mode and `noctis net kill` only require an active local session. `noctis net restore`
works from a TTY too (no network needed), so the user cannot lock themselves out.

### Helper verbs

pkexec selects the polkit action by executable path, so each group has its own thin launcher in
`/usr/libexec/noctis/`, all importing the same audited module `noctis_helper.py`, each accepting
only its own verbs. Every verb prints one JSON document `{"ok": true|false, "error"?: str, ...}`.

| Launcher | Verbs | Polkit action | Active session |
| --- | --- | --- | --- |
| `noctis-helper-security` | `apply daily\|secure-network\|lockdown` (refuses to relax) | `org.noctis.security.apply` | `yes` |
| `noctis-helper-relax` | `apply daily\|secure-network` | `org.noctis.security.relax` | `auth_admin` |
| `noctis-helper-kill` | `net-kill` | `org.noctis.net.kill` | `yes` |
| `noctis-helper-restore` | `net-restore` | `org.noctis.net.restore` | `auth_admin_keep` |
| `noctis-helper-vpn` | `killswitch on\|off` | `org.noctis.vpn.killswitch` | `auth_admin_keep` |
| `noctis-helper-state` | `refresh` | `org.noctis.state.refresh` | `yes` |
| `noctis-helper-system` | `boot-mode M`, `boot-menu --timeout N --default ID`, `brand-apply`, `edition-apply standard\|lite`, `snapshot-create D`, `snapshot-list`, `snapshot-restore N`, `update-apply [--offline]` | `org.noctis.system.configure` | `auth_admin_keep` |
| `noctis-helper-module` | `install ID`, `remove ID` | `org.noctis.module.manage` | `auth_admin_keep` |

Strictness order: daily < secure-network < lockdown.

## 6. Shell (Quickshell) ⇄ system

* Config root: `/usr/share/noctis/shell/` (QML). Launched as `qs -p /usr/share/noctis/shell`
  by the Hyprland session (`exec-once`), user overrides in `~/.config/noctis/shell/`.
* Reads `~/.config/noctis/generated/shell/state.json` (profile-driven layout) and
  `~/.config/noctis/generated/theme/colors.json` (palette, see §7) with file watching.
* IPC targets (`qs ipc call <target> <fn>`): `bar toggle`, `dock toggle`, `controlcenter open|close|toggle`,
  `security open|toggle`, `launcher toggle`, `wallpapers toggle`, `power toggle`, `widgets edit`.
  Hyprland keybinds call these.
* System actions: `Process { command: ["noctis", ..., "--json"] }` only.

## 7. Theme tokens

`~/.config/noctis/generated/theme/colors.json` (written by `noctis theme ...`, matugen or the
built-in mono palette):

```json
{"scheme": "dark", "source": "mono",
 "bg": "#0b0b0c", "bg_alt": "#141416", "surface": "#1b1b1e", "surface_alt": "#242428",
 "fg": "#ededed", "fg_dim": "#a6a6ad", "muted": "#6e6e76", "border": "#3a3a40",
 "accent": "#d8d8d8", "accent_fg": "#0b0b0c", "danger": "#ff5f5f", "warning": "#e5c07b", "ok": "#9ad19a",
 "font_ui": "Inter", "font_mono": "JetBrains Mono", "radius": 8}
```

Templates in `/usr/share/noctis/theme/templates/` render the same tokens for kitty, Hyprland
borders, btop, cava, fastfetch, hyprlock, GTK (adw-gtk3 + `gtk.css`), Qt (qt6ct + Kvantum), rofi.

## 8. Source tree → installed tree

`build/layout.map` is the only place that maps sources to targets.

| Source | Target |
| --- | --- |
| `cli/noctis/` | `/usr/lib/noctis/python/noctis/` |
| `cli/bin/` | `/usr/bin/` |
| `helper/` | `/usr/libexec/noctis/` |
| `desktop/hyprland/` | `/usr/share/noctis/hypr/` |
| `desktop/shell/` | `/usr/share/noctis/shell/` |
| `desktop/themes/` | `/usr/share/noctis/theme/` |
| `desktop/kde/` | `/usr/share/noctis/kde/` |
| `desktop/skel/` | `/etc/skel/` |
| `profiles/graphics/`, `profiles/security/` | `/usr/share/noctis/profiles/...` |
| `system/rootfs/` | `/` (sysctl, firewalld, NetworkManager, polkit, units, policies) |
| `boot/grub/noctis/` | `/usr/share/noctis/grub/` (copied to `/boot/grub2/themes/noctis` by the helper) |
| `boot/plymouth/<theme>/` | `/usr/share/plymouth/themes/<theme>/` |
| `login/sddm/noctis/` | `/usr/share/sddm/themes/noctis/` |
| `wallpapers/` | `/usr/share/noctis/wallpapers/` |
| `modules/*.json`, `modules/locks/` | `/usr/share/noctis/modules/` |
| `editions/` | `/usr/share/noctis/editions/` (active one: `/etc/noctis/edition.conf`, see [EDITIONS.md](EDITIONS.md)) |
| `docs/`, `security/*.md` | `/usr/share/doc/noctis/`, `/usr/share/doc/noctis/security/` |
| `branding/` | `/usr/share/noctis/branding/` |
| `desktop/kde/rootfs/`, `boot/rootfs/`, `login/rootfs/` | `/` |
| `installer/keys/` | `/usr/share/noctis/keys/` (`trusted-keys.json`, pinned keys) |
| `installer/repos/` | `/etc/yum.repos.d/` |
| `installer/target/` | `/usr/lib/noctis/install/` (`configure.sh`, `boot.sh`, can be run again as root) |

ISO additions to the official Fedora netinst image:

| Path on the ISO | Content |
| --- | --- |
| `/noctis.ks` | kickstart, passed with `inst.ks` |
| `/updates.img` | overlay of the installer runtime: assistant and pinned keys in `/usr/share/noctis-installer/`, signature enforcement, artwork |
| `/noctis/payload.tar.zst` + `.sha256` + `.manifest` | files installed on the target, verified before extraction |
| `/noctis/packages/*.list`, `editions/*.list` | package lists read by the assistant |
| `/noctis/repo/` (full edition only) | offline repository, every RPM signature-checked at build and again before the installation |

Login manager: **SDDM** (Fedora package, themeable in QML). The Plasma Login Manager 6.8 package
ships no theme directory, so it cannot carry the requested welcome and profile animations.

### Terminal layouts opened with the session

`/usr/share/noctis/hypr/sessions/<id>.json`, named by `session.layout_preset` of a graphics profile: `schema`, `id`,
`name`, `description`, `workspace` (1-9), `focus` (tile id) and `tiles`, opened in order. A tile has `id`, `class` (exact
window class, starts with `noctis-tile-`), `command` (argv, never a shell line) and, except the first one, `of`
(parent tile), `split` (`right|down|left|up`) and `size` (fraction of the parent's area).

## 9. Third-party sources (exhaustive list — anything else needs a docs/PROVENANCE.md entry)

| Source | Why | Trust anchor |
| --- | --- | --- |
| Fedora 45 (fedora, updates, fedora-cisco-openh264) | everything possible | Fedora 45 key `4F50 A611 4CD5 C697 6A7F 1179 655A 4B02 F577 861E` |
| COPR `sdegler/hyprland` | Hyprland was retired from Fedora (releng #12969) | COPR key `64BB BF01 3D1C A5E4 BE5B 0552 C043 1042 0786 2204` |

Optional modules may add more sources only through `noctis module install`, which shows the
source and key fingerprint before enabling anything.
