"""Boot menu and boot animation, system snapshots and updates.

Nothing here ever restarts the machine: verbs that only take effect at the next start say so in
their result ("reboot_required").
"""

import contextlib
import ctypes
import json
import os
import re
import shutil
import signal
import subprocess
import syslog

import noctis_helper as core
from noctis_helper import HelperError, Lock, UsageError, log, ok, output, run, tool

GRUB_DEFAULTS = "/etc/default/grub"
GRUB_CFG = "/boot/grub2/grub.cfg"
BOOT = "/boot"
MODULES_DIR = "/usr/lib/modules"
PLYMOUTH_CONF = "/etc/plymouth/plymouthd.conf"

# Same values as installer/target/boot.sh.
BOOT_MODES = {
    "cinematic": {"timeout": 5, "theme": "noctis-cinematic"},
    "performance": {"timeout": 2, "theme": "noctis-minimal"},
}

KERNEL_VERSION = re.compile(r"[0-9][A-Za-z0-9._+~-]{1,120}")


@contextlib.contextmanager
def exclusive(wait=20.0):
    """Boot files, RPM packages and snapshots change together or not at all. Closing the terminal or
    Ctrl+C would stop the helper but not DNF, and nothing would record what was installed."""
    with Lock("packages", wait=wait):
        refuse_pending_restore()
        # Handlers instead of SIG_IGN, which the programs started from here would inherit.
        previous = {number: signal.signal(number, lambda *_: None) for number in (signal.SIGHUP, signal.SIGINT)}
        try:
            yield
        finally:
            for number, handler in previous.items():
                signal.signal(number, handler)


# ------------------------------------------------------------------------------------ GRUB


def set_grub_keys(text, changes):
    """Replace KEY=value lines (commented ones included) and append the missing keys."""
    lines = [line for line in text.splitlines() if not any(re.match(rf"\s*#?\s*{key}=", line) for key in changes)]
    lines += [f"{key}={value}" for key, value in changes.items() if value is not None]
    return "\n".join(lines) + "\n"


def windows_entry(grub_cfg):
    """Identifier of the first Windows entry that os-prober generated, or None."""
    for line in grub_cfg.splitlines():
        match = re.match(r"\s*menuentry\s+'((?:[^']|'\\'')*)'.*\$menuentry_id_option\s+'(osprober-[A-Za-z0-9_./-]+)'", line)
        if match and ("windows" in match[1].lower() or "--class windows" in line):
            return match[2]
    return None


def build_grub_cfg():
    """Generate a menu next to the live one, check it, and return (temporary path, text)."""
    live = core.path(GRUB_CFG)
    candidate = live.with_name("grub.cfg.noctis-new")
    candidate.unlink(missing_ok=True)
    try:
        run(["grub2-mkconfig", "-o", str(candidate)], timeout=300)
        run(["grub2-script-check", str(candidate)], timeout=30)
        text = core.read_text(candidate)
        # The check above accepts an empty file: a menu without any system must never go live.
        if not re.search(r"^\s*(blscfg|menuentry\s)", text, re.M):
            raise HelperError("Le menu de démarrage généré ne contient aucun système.")
    except HelperError:
        candidate.unlink(missing_ok=True)
        raise
    return candidate, text


def update_grub(changes, windows_default=False):
    """Change /etc/default/grub and regenerate the menu. On any failure the previous file comes
    back and the live menu has not been touched."""
    defaults = core.path(GRUB_DEFAULTS)
    if not defaults.exists():
        raise HelperError(f"{GRUB_DEFAULTS} est absent : GRUB n'est pas configuré sur ce système.")
    if not core.path(GRUB_CFG).parent.is_dir():
        raise HelperError("Le répertoire de GRUB est absent : ce système démarre autrement.")
    previous = defaults.read_bytes()
    core.atomic_write(f"{defaults}.noctis-previous", previous)
    candidate = None
    try:
        core.atomic_write(defaults, set_grub_keys(previous.decode("utf-8", "replace"), changes))
        candidate, text = build_grub_cfg()
        if windows_default:
            entry = windows_entry(text)
            if entry is None:
                raise HelperError("Windows n'a pas été trouvé par GRUB : le choix par défaut n'a pas été modifié.")
            core.atomic_write(defaults, set_grub_keys(core.read_text(defaults), {"GRUB_DEFAULT": entry}))
            candidate, text = build_grub_cfg()
        live = core.path(GRUB_CFG)
        if live.exists():
            shutil.copy2(live, live.with_name("grub.cfg.noctis-previous"))
        os.chmod(candidate, 0o600)
        os.replace(candidate, live)
    except BaseException:
        if candidate is not None:
            candidate.unlink(missing_ok=True)
        core.atomic_write(defaults, previous)
        raise


def grub_settings():
    values = core.read_conf(core.path(GRUB_DEFAULTS))
    default = values.get("GRUB_DEFAULT", "0")
    if default.startswith("osprober-"):
        choice = "windows"
    elif default == "saved" and core.conf_bool(values, "GRUB_SAVEDEFAULT"):
        choice = "saved"
    else:
        choice = "fedora"
    timeout = values.get("GRUB_TIMEOUT", "")
    return {"timeout": int(timeout) if timeout.isdigit() else None, "default": choice}


def verb_boot_menu(args):
    options = parse_options(args, {"--timeout", "--default"})
    if not options:
        raise UsageError("Utilisation : boot-menu [--timeout SECONDES] [--default fedora|windows|saved].")
    changes = {}
    if "--timeout" in options:
        changes["GRUB_TIMEOUT"] = str(core.valid_int(options["--timeout"], 0, 60, "délai"))
        changes["GRUB_TIMEOUT_STYLE"] = "menu"
    choice = options.get("--default")
    if choice is not None:
        if choice not in ("fedora", "windows", "saved"):
            raise UsageError("Choix par défaut inconnu : fedora, windows ou saved.")
        # Entry 0 is always the most recent Fedora kernel.
        changes["GRUB_DEFAULT"] = "saved" if choice == "saved" else "0"
        changes["GRUB_SAVEDEFAULT"] = "true" if choice == "saved" else "false"
        if choice == "windows":
            changes["GRUB_DISABLE_OS_PROBER"] = "false"
    with exclusive():
        update_grub(changes, windows_default=choice == "windows")
        # Fedora hides the menu of single-system machines through this variable, whatever the timeout.
        if ok(["grub2-editenv", "-", "list"]):
            ok(["grub2-editenv", "-", "unset", "menu_auto_hide"])
        return {"menu": grub_settings()}


# ------------------------------------------------------------------- boot animation, initramfs


def plymouth_theme():
    return core.read_conf(core.path(PLYMOUTH_CONF)).get("Theme", "")


def installed_kernels():
    """Versions that have both modules and a kernel image in /boot, the most recent first."""
    found = []
    for directory in core.path(MODULES_DIR).glob("*"):
        if KERNEL_VERSION.fullmatch(directory.name) and (core.path(BOOT) / f"vmlinuz-{directory.name}").exists():
            found.append(directory.name)
    return sorted(found, key=version_key, reverse=True)


def version_key(version):
    return [(1, int(part), "") if part.isdigit() else (0, 0, part) for part in re.findall(r"\d+|[a-z]+", version)]


def rebuild_initramfs(theme):
    """Regenerate every initramfs beside the current one; only a checked image replaces it, so a
    failure or a power cut always leaves the machine bootable."""
    kernels = installed_kernels()
    if not kernels:
        raise HelperError("Aucun noyau installé n'a été trouvé dans /boot.")
    for kernel in kernels:
        image = core.path(BOOT) / f"initramfs-{kernel}.img"
        candidate = image.with_name(f".{image.name}.noctis-new")
        candidate.unlink(missing_ok=True)
        needed = image.stat().st_size * 5 // 4 if image.exists() else 64 << 20
        if shutil.disk_usage(image.parent).free < needed:
            raise HelperError("Espace insuffisant dans /boot pour régénérer l'image de démarrage : supprimez un ancien noyau.")
        core.progress(f"Reconstruction de l'image de démarrage ({kernel})…")
        try:
            run(["dracut", "--force", "--quiet", str(candidate), kernel], timeout=900)
            content = output(["lsinitrd", str(candidate)], timeout=120)
            if f"lib/modules/{kernel}" not in content:
                raise HelperError(f"L'image de démarrage générée pour {kernel} est incomplète.")
            if theme and f"plymouth/themes/{theme}/" not in content:
                raise HelperError(f"Le thème {theme} manque dans l'image de démarrage de {kernel}.")
            if image.exists():
                shutil.copymode(image, candidate)
            os.replace(candidate, image)
        finally:
            candidate.unlink(missing_ok=True)
    return kernels


def set_plymouth_theme(theme, force=False):
    """Select the theme and put it in every initramfs. Returns the kernels that were updated."""
    if not tool("plymouth-set-default-theme"):
        raise HelperError("Plymouth n'est pas installé.")
    if not core.path(f"/usr/share/plymouth/themes/{theme}/{theme}.plymouth").exists():
        raise HelperError(f"Le thème de démarrage {theme} n'est pas installé.")
    if plymouth_theme() == theme and not force:
        return []
    conf = core.path(PLYMOUTH_CONF)
    previous = conf.read_bytes() if conf.exists() else None
    if previous is not None:
        core.atomic_write(f"{conf}.noctis-previous", previous)
    try:
        run(["plymouth-set-default-theme", theme])
        return rebuild_initramfs(theme)
    except HelperError:
        if previous is None:
            conf.unlink(missing_ok=True)
        else:
            core.atomic_write(conf, previous)
        raise


def verb_boot_mode(args):
    if len(args) != 1 or args[0] not in BOOT_MODES:
        raise UsageError("Utilisation : boot-mode cinematic|performance.")
    mode = BOOT_MODES[args[0]]
    with exclusive():
        before = plymouth_theme()
        kernels = set_plymouth_theme(mode["theme"])
        try:
            update_grub({"GRUB_TIMEOUT": str(mode["timeout"]), "GRUB_TIMEOUT_STYLE": "menu"})
        except HelperError:
            if kernels and before:
                with contextlib.suppress(HelperError):
                    set_plymouth_theme(before)
            raise
        return {"mode": args[0], "theme": mode["theme"], "kernels": kernels, "menu": grub_settings(), "reboot_required": True}


def verb_brand_apply(args):
    import noctis_branding

    return noctis_branding.verb_brand_apply(args)


def verb_edition_apply(args):
    import noctis_edition

    return noctis_edition.verb_edition_apply(args)


# ------------------------------------------------------------------------------- arguments


def parse_options(args, names):
    """Parse "--name value" pairs; each option at most once, nothing else accepted."""
    options = {}
    index = 0
    while index < len(args):
        name = args[index]
        if name not in names or name in options or index + 1 >= len(args):
            raise UsageError("Options acceptées : " + ", ".join(f"{item} VALEUR" for item in sorted(names)) + ".")
        options[name] = args[index + 1]
        index += 2
    return options


# ------------------------------------------------------------------------------- snapshots


def snapper_command(config, *arguments, check=True, timeout=120):
    """Through snapperd when it answers: working around it would leave its list out of date, so that
    "snapper list" and the timers would no longer see what was created here. Without D-Bus (offline
    update, rescue shell) snapper works alone."""
    try:
        return run(["snapper", "-c", config, *arguments], check=True, timeout=timeout)
    except HelperError:
        return run(["snapper", "--no-dbus", "-c", config, *arguments], check=check, timeout=timeout)


def snapper(config, *arguments, check=True, timeout=120):
    """Same as snapper_command, with JSON output."""
    try:
        return run(["snapper", "--jsonout", "-c", config, *arguments], check=True, timeout=timeout)
    except HelperError:
        return run(["snapper", "--no-dbus", "--jsonout", "-c", config, *arguments], check=check, timeout=timeout)


def snapper_configs():
    if not tool("snapper"):
        raise HelperError("Snapper n'est pas installé : les instantanés ne sont pas disponibles.")
    found = [item.name for item in sorted(core.path("/etc/snapper/configs").glob("*")) if re.fullmatch(r"[A-Za-z0-9_-]{1,32}", item.name)]
    if "root" not in found:
        raise HelperError("Les instantanés ne sont pas configurés (le disque système n'utilise peut-être pas Btrfs).")
    return ["root", *(name for name in found if name != "root")]


def list_snapshots(config):
    try:
        document = json.loads(snapper(config, "list", "--disable-used-space").stdout or "{}")
    except ValueError:
        raise HelperError("La liste des instantanés est illisible.") from None
    found = []
    for item in document.get(config) or []:
        if not isinstance(item.get("number"), int) or item["number"] == 0:
            continue
        userdata = item.get("userdata") or {}
        found.append({
            "config": config,
            "number": item["number"],
            "type": item.get("type"),
            "pre_number": item.get("pre-number"),
            "date": item.get("date"),
            "description": item.get("description") or "",
            "cleanup": item.get("cleanup") or None,
            "important": userdata.get("important") == "yes",
        })
    return found


def create_snapshot(config, description, *extra):
    printed = snapper_command(config, "create", "--print-number", "--cleanup-algorithm", "number", "--description", description, *extra,
                              timeout=120).stdout.strip()
    if not printed.isdigit():
        raise HelperError("Snapper n'a pas indiqué le numéro de l'instantané créé.")
    return int(printed)


def verb_snapshot_create(args):
    if len(args) != 1:
        raise UsageError("Utilisation : snapshot-create DESCRIPTION.")
    description = core.valid_text(args[0], "description", 100)
    with exclusive():
        return {"snapshots": [{"config": name, "number": create_snapshot(name, description)} for name in snapper_configs()]}


def verb_snapshot_list(args):
    core.no_arguments(args)
    return {"snapshots": [item for name in snapper_configs() for item in list_snapshots(name)], "restore_pending": restore_pending()}


# Restoring replaces the whole system subvolume instead of copying files back into the running one:
# the change is atomic, complete, and takes effect at the next start.

TOP_LEVEL = "/run/noctis/btrfs-top"
BOOT_ENTRY = "/usr/libexec/noctis/noctis-boot-entry"
PERFORMANCE_ENTRY = "/boot/grub2/noctis-performance.cfg"
# Either of these makes the next start install an offline update.
OFFLINE_LINKS = ("system-update", "etc/system-update")
OFFLINE_DATA = "usr/lib/sysimage/libdnf5/offline"
ENTRIES = "/boot/loader/entries"
DISABLED_ENTRIES = "/boot/loader/noctis-disabled"
RENAME_EXCHANGE = 2
AT_FDCWD = -100


def root_filesystem():
    """[type, subvolume path, source] of the running system."""
    facts = output(["findmnt", "--noheadings", "--raw", "--output", "FSTYPE,FSROOT,SOURCE", "--target", "/"]).split()
    return facts if len(facts) == 3 else ["", "", ""]


def restore_pending():
    """True between a restoration and the restart: the running subvolume has been set aside, and the
    snapshots already belong to the new one."""
    return ".noctis-before-" in root_filesystem()[1]


def refuse_pending_restore():
    if restore_pending():
        raise HelperError("Une restauration attend le redémarrage de l'ordinateur : redémarrez d'abord.")


def exchange(first, second):
    """Atomically swap two directory entries: there is no instant without a system subvolume."""
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.renameat2(AT_FDCWD, os.fsencode(first), AT_FDCWD, os.fsencode(second), RENAME_EXCHANGE) != 0:
        error = ctypes.get_errno()
        raise HelperError(f"Échange des sous-volumes impossible ({os.strerror(error)}).")


def system_subvolume():
    """(block device, subvolume name) of /, or an error when the layout is not the expected one."""
    facts = root_filesystem()
    if facts[0] != "btrfs":
        raise HelperError("La restauration demande un disque système Btrfs.")
    name, device = facts[1].lstrip("/"), facts[2].split("[", 1)[0]
    if not re.fullmatch(r"[A-Za-z0-9@_-]{1,64}", name):
        raise HelperError("La racine du système n'est pas un sous-volume de premier niveau : restauration refusée.")
    flags = re.search(r"\brootflags=(\S+)", core.read_text("/proc/cmdline"))
    selected = re.search(r"(?:^|,)subvol=/?([^,]+)", flags[1]) if flags else None
    if not selected or selected[1] != name:
        raise HelperError("Le noyau ne démarre pas sur ce sous-volume par son nom : restauration refusée.")
    for line in core.read_text(core.path("/etc/fstab")).splitlines():
        fields = line.split("#", 1)[0].split()
        if len(fields) >= 4 and fields[1] == "/" and "subvolid=" in fields[3]:
            raise HelperError("/etc/fstab désigne la racine par subvolid= : restauration refusée.")
    return device, name


@contextlib.contextmanager
def top_level(device):
    target = core.path(TOP_LEVEL)
    target.mkdir(parents=True, exist_ok=True, mode=0o700)
    run(["mount", "-t", "btrfs", "-o", "subvolid=5,nosuid,nodev,noexec", device, str(target)])
    try:
        yield target
    finally:
        if not ok(["umount", str(target)]):
            ok(["umount", "--lazy", str(target)])


def entry_kernel(entry):
    match = re.search(r"^linux\s+\S*?vmlinuz-(\S+)", core.read_text(entry), re.M)
    return match[1] if match else None


def align_boot_entries(available):
    """/boot is not part of snapshots. Entries of kernels that the restored system has no modules
    for are set aside, and come back when a later restoration brings their modules again."""
    entries, disabled = core.path(ENTRIES), core.path(DISABLED_ENTRIES)
    moved = []
    for source, target, wanted in ((entries, disabled, False), (disabled, entries, True)):
        for entry in sorted(source.glob("*.conf")):
            kernel = entry_kernel(entry)
            if kernel is None or "rescue" in kernel or (kernel in available) != wanted:
                continue
            if wanted and not (core.path(BOOT) / f"vmlinuz-{kernel}").exists():
                continue
            target.mkdir(mode=0o700, parents=True, exist_ok=True)
            os.replace(entry, target / entry.name)
            if not wanted:
                moved.append(kernel)
    return moved


def prepare_restored(system):
    """Adapt the writable copy of a snapshot before it becomes the system. Returns warnings."""
    import noctis_security

    warnings = []
    scheduled = [system / name for name in OFFLINE_LINKS if (system / name).is_symlink()]
    if scheduled:
        for link in scheduled:
            link.unlink()
        shutil.rmtree(system / OFFLINE_DATA, ignore_errors=True)
        warnings.append("Une mise à jour était programmée dans cet instantané : elle est annulée.")
    return warnings + noctis_security.carry_over(system)


def nested_subvolumes(top, name):
    """Subvolumes directly inside another one, relative to it (.snapshots, /var/lib/machines...)."""
    found = []
    for line in output(["btrfs", "subvolume", "list", "-o", str(top / name)], timeout=60).splitlines():
        path = line.split(" path ", 1)[-1]
        if path.startswith(f"{name}/"):
            found.append(path[len(name) + 1:])
    return sorted(found)


def verb_snapshot_restore(args):
    if len(args) != 1:
        raise UsageError("Utilisation : snapshot-restore NUMÉRO (instantané du système, config « root »).")
    number = core.valid_int(args[0], 1, 999999, "numéro d'instantané")
    with exclusive():
        snapper_configs()
        if number not in {item["number"] for item in list_snapshots("root")}:
            raise HelperError(f"L'instantané n° {number} du système n'existe pas.")
        device, name = system_subvolume()
        source = core.path(f"/.snapshots/{number}/snapshot")
        available = {item.name for item in (source / MODULES_DIR.lstrip("/")).glob("*") if (item / "modules.dep").exists()}
        bootable = [item.name[8:] for item in core.path(BOOT).glob("vmlinuz-*") if item.name[8:] in available]
        if not bootable:
            raise HelperError("Cet instantané ne contient les modules d'aucun noyau encore présent dans /boot : il ne pourrait pas démarrer.")
        if core.path("/system-update").is_symlink():
            raise HelperError("Une mise à jour est programmée au prochain démarrage : appliquez-la ou annulez-la d'abord (sudo dnf5 offline clean).")

        safety = create_snapshot("root", f"Avant restauration de l'instantané {number}", "--userdata", "important=yes")
        stamp = core.now().replace("-", "").replace(":", "")
        fresh, kept = f"{name}.noctis-new", f"{name}.noctis-before-{stamp}"
        warnings = []
        with top_level(device) as top:
            for old in sorted(top.glob(f"{name}.noctis-*")):
                # Left by an earlier restoration, never the subvolume in use: a second restoration
                # before the restart is refused above.
                if not ok(["btrfs", "subvolume", "delete", str(old)], timeout=120):
                    warnings.append(f"Ancien sous-volume conservé : {old.name}.")
            run(["btrfs", "subvolume", "snapshot", str(top / name / ".snapshots" / str(number) / "snapshot"), str(top / fresh)], timeout=120)
            try:
                warnings += prepare_restored(top / fresh)
                exchange(top / name, top / fresh)
            except (HelperError, OSError) as error:
                ok(["btrfs", "subvolume", "delete", str(top / fresh)], timeout=120)
                raise HelperError(f"Restauration abandonnée, rien n'a changé : {error}") from None
            os.replace(top / fresh, top / kept)
            for nested in nested_subvolumes(top, kept):
                target = top / name / nested
                try:
                    if target.exists():
                        target.rmdir()
                    (top / kept / nested).rename(target)
                except OSError as error:
                    warnings.append(f"Le sous-volume « {nested} » est resté dans {kept} ({error.strerror}).")
        disabled = align_boot_entries(available)
        if core.path(PERFORMANCE_ENTRY).exists() and not ok([BOOT_ENTRY, "update"], timeout=60):
            core.path(PERFORMANCE_ENTRY).unlink(missing_ok=True)
            warnings.append("L'entrée « Ultra Performance » a été retirée du menu de démarrage.")
        log(f"system subvolume replaced by snapshot {number}, previous state kept as {kept} and snapshot {safety}", syslog.LOG_NOTICE)
        if disabled:
            warnings.append("Noyaux retirés du menu de démarrage car absents de l'instantané : " + ", ".join(disabled) + ".")
        return {
            "restored": number,
            "safety_snapshot": safety,
            "kept_subvolume": kept,
            "reboot_required": True,
            "message": "L'instantané sera utilisé au prochain démarrage. Redémarrez rapidement : ce qui est modifié d'ici là ne sera pas conservé.",
            "warnings": warnings,
        }


# --------------------------------------------------------------------------------- updates

# Programs that keep running the old code until the machine restarts.
REBOOT_PACKAGES = {
    "kernel", "kernel-core", "kernel-modules-core", "linux-firmware", "microcode_ctl", "glibc", "systemd", "dbus-broker",
    "dbus-daemon", "openssl-libs", "gnutls", "selinux-policy-targeted", "cryptsetup-libs",
}


def installed_packages():
    listing = run(["rpm", "-qa", "--qf", "%{NAME}\t%{EPOCHNUM}:%{VERSION}-%{RELEASE}.%{ARCH}\n"], timeout=120).stdout
    return {tuple(line.split("\t", 1)) for line in listing.splitlines() if "\t" in line}


def dnf(*arguments, check=True, env=None):
    """Run dnf5 and forward what it says to stderr. There is no time limit, because interrupting an
    RPM transaction would damage the system; its own session and the signals handled in exclusive()
    keep both programs alive when the window that started them is closed."""
    program = tool("dnf5")
    if program is None:
        raise HelperError("DNF est absent.")
    lines = []
    with subprocess.Popen(
        [program, "-y", *arguments], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace",
        env=core.ENVIRONMENT if env is None else env, cwd="/", umask=0o022, start_new_session=True,
    ) as process:
        for line in process.stdout:
            lines.append(line)
            core.progress(line)
    text = "".join(lines)
    if check and process.returncode != 0:
        log(f"dnf5 {' '.join(arguments)[:200]} failed with status {process.returncode}: {' '.join(lines[-4:])}", syslog.LOG_ERR)
        raise HelperError("DNF a signalé une erreur.", detail="".join(lines[-15:]).strip())
    return subprocess.CompletedProcess(arguments, process.returncode, text, "")


def dnf_error(error):
    """Explain the usual causes instead of showing a bare exit code."""
    detail = str(error.details.get("detail", ""))
    if re.search(r"(Could not resolve host|Couldn't connect|Failed to download|Cannot download|Timeout)", detail, re.I):
        return HelperError("Téléchargement impossible : vérifiez la connexion et le profil de sécurité (le verrouillage bloque les mises à jour).", detail=detail)
    if re.search(r"(No space left|At least \d+.* more space)", detail, re.I):
        return HelperError("Espace disque insuffisant.", detail=detail)
    if re.search(r"(Signature verification failed|OpenPGP check for package .* failed)", detail):
        return HelperError("Signature de paquet refusée : rien n'a été installé.", detail=detail)
    return HelperError("DNF a signalé une erreur.", detail=detail)


def verb_update_apply(args):
    if args not in ([], ["--offline"]):
        raise UsageError("Utilisation : update-apply [--offline].")
    with exclusive():
        if args:
            return update_offline()
        before, warnings = installed_packages(), []
        try:
            dnf("upgrade", "--refresh")
        except HelperError as error:
            if installed_packages() == before:
                raise dnf_error(error) from None
            warnings.append("La mise à jour est installée, mais DNF a signalé une erreur (journalctl -t noctis-helper).")
        updated = [{"name": name, "version": version.split(":", 1)[-1]} for name, version in sorted(installed_packages() - before)]
        log(f"{len(updated)} packages updated")
        return {
            "offline_scheduled": False,
            "count": len(updated),
            "updated": updated,
            "reboot_required": any(item["name"] in REBOOT_PACKAGES for item in updated),
            "warnings": warnings,
        }


def update_offline():
    """Download now, install at the next start in systemd's minimal update mode."""
    try:
        result = dnf("upgrade", "--refresh", "--offline")
        if re.search(r"^Nothing to do", result.stdout, re.M):
            return {"offline_scheduled": False, "count": 0, "updated": [], "reboot_required": False}
        # "offline reboot" arms the transaction; this documented variable keeps it from restarting.
        dnf("offline", "reboot", env={**core.ENVIRONMENT, "DNF_SYSTEM_UPGRADE_NO_REBOOT": "1"})
    except HelperError as error:
        raise dnf_error(error) from None
    if not core.path("/system-update").is_symlink():
        raise HelperError("La mise à jour a été téléchargée mais n'a pas pu être programmée.")
    return {"offline_scheduled": True, "reboot_required": True, "message": "La mise à jour sera installée au prochain démarrage."}
