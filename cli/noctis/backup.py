"""Backups: system snapshots (helper), archives of the personal configuration, restic for everything else."""
import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

from . import __version__, engine, paths, privileged, state, util
from .errors import NoctisError, UsageError

PARTS = ("noctis", "hypr")
# Regenerated or bulky, hence left out of archives and kept as they are by a restoration.
KEPT = ("generated", "wallpapers")
AUTOMATIC_KEEP = 10
META = "noctis-backup.json"
_ARCHIVE = re.compile(r"(config|auto)-\d{8}-\d{6}(-\d+)?")


# Snapshots ------------------------------------------------------------------------------------

def _snapshot(row):
    config, number = row.get("config", "root"), row.get("number")
    return {"id": number if config == "root" else f"{config}:{number}", "config": config, "date": row.get("date") or "",
            "description": row.get("description") or "", "type": row.get("type") or "single", "important": bool(row.get("important")),
            "restorable": config == "root"}


def snapshots():
    """System snapshots, newest first. Reading them needs an administrator."""
    rows = [_snapshot(row) for row in privileged.call("system", "snapshot-list").get("snapshots", []) if isinstance(row, dict)]
    return sorted(rows, key=lambda row: row["date"], reverse=True)


def create_snapshot(description):
    description = " ".join(description.split())
    if not 1 <= len(description) <= 80 or description.startswith("-") or not description.isprintable():
        raise UsageError("La description doit contenir de 1 à 80 caractères imprimables, sans tiret au début.")
    answer = privileged.call("system", "snapshot-create", description)
    made = [_snapshot({**row, "description": description, "date": util.now()}) for row in answer.get("snapshots", [])]
    return {"id": made[0]["id"] if made else None, "snapshots": made}


def restore_snapshot(number):
    if not re.fullmatch(r"[1-9]\d{0,8}", str(number)):
        raise UsageError("Indiquez le numéro d'un instantané système (noctis backup list --admin).")
    return privileged.call("system", "snapshot-restore", str(number), live=True)


# Configuration archives -----------------------------------------------------------------------

def _folder():
    return paths.state() / "backups"


def _skip(information):
    parts = Path(information.name).parts
    return None if len(parts) > 2 and parts[1] == "noctis" and parts[2] in KEPT or not (information.isfile() or information.isdir()) else information


def archive(reason, automatic=False):
    """Save ~/.config/noctis and ~/.config/hypr. Returns the identifier."""
    present = [name for name in PARTS if (paths.config_home() / name).is_dir()]
    if not present:
        raise NoctisError("Aucune configuration personnelle à sauvegarder.")
    _folder().mkdir(parents=True, exist_ok=True, mode=0o700)
    stem = base = f"{'auto' if automatic else 'config'}-{time.strftime('%Y%m%d-%H%M%S')}"
    serial = 1
    while (_folder() / f"{stem}.tar.gz").exists():
        serial += 1
        stem = f"{base}-{serial}"
    temporary = _folder() / f".{stem}.partial"
    meta = json.dumps({"date": time.strftime("%Y-%m-%dT%H:%M:%S"), "reason": reason, "version": __version__,
                       "profile": state.current_profile()}, ensure_ascii=False).encode()
    try:
        # Links are followed: configurations kept in a separate repository are saved for real.
        with tarfile.open(temporary, "w:gz", dereference=True) as tar:
            entry = tarfile.TarInfo(META)
            entry.size, entry.mtime = len(meta), int(time.time())
            tar.addfile(entry, io.BytesIO(meta))
            for name in present:
                tar.add(paths.config_home() / name, f"config/{name}", filter=_skip)
        os.chmod(temporary, 0o600)
        temporary.rename(_folder() / f"{stem}.tar.gz")
    except (OSError, tarfile.TarError) as error:
        raise NoctisError(f"Sauvegarde impossible : {error}") from None
    finally:
        temporary.unlink(missing_ok=True)
    for old in sorted(_folder().glob("auto-*.tar.gz"))[:-AUTOMATIC_KEEP]:
        old.unlink(missing_ok=True)
    return stem


def _meta(file):
    with contextlib.suppress(OSError, tarfile.TarError, ValueError, AttributeError, EOFError), tarfile.open(file, "r:gz") as tar:
        first = tar.next()
        if first is not None and first.name == META and first.size < 65536:
            document = json.loads(tar.extractfile(first).read())
            return document if isinstance(document, dict) else {}
    return {}


def configurations():
    """Archives and rollback points, newest first."""
    rows = [{"id": point["id"], "date": point["date"], "reason": point["reason"], "kind": "point"} for point in engine.points()]
    for file in _folder().glob("*.tar.gz"):
        stem = file.name.removesuffix(".tar.gz")
        if _ARCHIVE.fullmatch(stem):
            meta = _meta(file)
            rows.append({"id": stem, "date": str(meta.get("date", "")), "reason": str(meta.get("reason", "")) or "Sauvegarde", "kind": "archive",
                         "size": file.stat().st_size})
    return sorted(rows, key=lambda row: row["date"], reverse=True)


def _extract(file, target):
    """Unpack an archive after checking that it only holds the two expected directories."""
    with tarfile.open(file, "r:gz") as tar:
        members = []
        for member in tar:
            parts = Path(member.name).parts
            if member.name == META:
                continue
            if len(parts) < 2 or parts[0] != "config" or parts[1] not in PARTS or ".." in parts or not (member.isfile() or member.isdir()):
                raise NoctisError(f"Archive refusée : contenu inattendu ({member.name}).")
            members.append(member)
        # "data" also drops special permissions and refuses anything that leaves the directory.
        tar.extractall(target, members, filter="data")


def restore_configuration(identifier):
    """Return to an archive or to a rollback point. The current state is archived first."""
    if not _ARCHIVE.fullmatch(identifier):
        with util.lock():
            return {"id": identifier, "kind": "point", "profile": engine.restore(identifier)}
    file = _folder() / f"{identifier}.tar.gz"
    if not file.is_file():
        raise NoctisError(f"Sauvegarde inconnue : {identifier}")
    home = paths.config_home()
    with util.lock():
        safety = archive(f"Avant restauration de {identifier}", automatic=True) if any((home / name).is_dir() for name in PARTS) else None
        with tempfile.TemporaryDirectory(prefix=".noctis-restore-", dir=home) as directory:
            work = Path(directory)
            try:
                _extract(file, work)
            except (OSError, tarfile.TarError, EOFError) as error:
                raise NoctisError(f"Archive endommagée : {error}") from None
            swapped = []
            try:
                for name in PARTS:
                    fresh = work / "config" / name
                    if not fresh.is_dir():
                        continue
                    previous = work / f"previous-{name}"
                    existed = (home / name).exists() or (home / name).is_symlink()
                    if existed:
                        (home / name).rename(previous)
                    swapped.append((name, previous if existed else None))
                    fresh.rename(home / name)
                    for kept in KEPT if name == "noctis" and existed else ():
                        if (previous / kept).exists() and not (home / name / kept).exists():
                            shutil.copytree(previous / kept, home / name / kept, symlinks=True)
                result = engine.activate(state.load(), f"restauration de {identifier}", keep_point=False)
            except (NoctisError, OSError) as error:
                for name, previous in reversed(swapped):
                    if (home / name).exists():
                        (home / name).rename(work / f"refused-{name}")
                    if previous is not None:
                        previous.rename(home / name)
                message = error.message if isinstance(error, NoctisError) else str(error)
                raise NoctisError(f"Restauration annulée, votre configuration est intacte : {message}") from None
    return {"id": identifier, "kind": "archive", "profile": result["profile"]["id"], "previous": safety, "warnings": result["warnings"]}


# External backup ------------------------------------------------------------------------------

def _run_restic(command, quiet):
    """Follow "restic --json": progress for people, summary for the caller."""
    summary, shown = {}, 0.0
    # stdin is inherited: restic asks for the password itself, Noctis never sees it.
    with subprocess.Popen([str(part) for part in command], stdout=subprocess.PIPE, text=True, encoding="utf-8", errors="replace") as process:
        for line in process.stdout:
            try:
                message = json.loads(line)
            except ValueError:
                continue
            if message.get("message_type") == "summary":
                summary = message
            elif message.get("message_type") == "status" and not quiet and time.monotonic() - shown > 2:
                shown = time.monotonic()
                util.progress(f"{100 * message.get('percent_done', 0):.0f} % ({util.human_size(message.get('bytes_done', 0))} "
                              f"sur {util.human_size(message.get('total_bytes', 0))})")
    return process.returncode, summary


_RESTIC_ERRORS = {10: "le dépôt n'existe pas à cet endroit", 11: "le dépôt est verrouillé par une autre sauvegarde", 12: "mot de passe incorrect"}


def external(target, password_file=None, include=None, quiet=False):
    """Encrypted backup of the home directory (or of chosen paths) to a restic repository."""
    if not util.have("restic"):
        raise NoctisError("restic n'est pas installé : sudo dnf install restic")
    warnings, options, home = [], [], paths.home()
    if password_file:
        secret = Path(password_file).expanduser().absolute()
        if not secret.is_file():
            raise NoctisError(f"Fichier de mot de passe introuvable : {secret}")
        if secret.stat().st_mode & 0o077:
            warnings.append(f"Le fichier de mot de passe est lisible par d'autres comptes : chmod 600 {paths.display(secret)}")
        options = ["--password-file", secret]
    elif not sys.stdin.isatty():
        raise UsageError("Sans terminal, indiquez --password-file : le mot de passe n'est jamais accepté sur la ligne de commande.")
    remote = re.match(r"(sftp|rest|s3|b2|azure|gs|rclone|swift):", target)
    if remote:
        repository, exists = target, None
    else:
        place = Path(target).expanduser().absolute()
        if not place.is_dir():
            if not place.parent.is_dir():
                raise NoctisError(f"Dossier introuvable : {place.parent} (le disque externe est-il monté ?)")
            place.mkdir(mode=0o700)
        if not os.access(place, os.W_OK):
            raise NoctisError(f"Écriture impossible dans {place}")
        exists = (place / "config").is_file() and (place / "keys").is_dir()
        if not exists and any(place.iterdir()):
            place = place / "noctis-restic"
            place.mkdir(mode=0o700, exist_ok=True)
            exists = (place / "config").is_file()
        if place.stat().st_dev == home.stat().st_dev:
            warnings.append("La destination est sur le même disque que vos données : elle ne protège pas d'une panne de ce disque.")
        repository = str(place)
    base = ["restic", "--repo", repository, *options]
    if exists is None:
        exists = util.interactive([*base, "cat", "config"]) != 10 if not quiet else util.run([*base, "cat", "config"], timeout=120).returncode != 10
    if not exists:
        util.progress("Création du dépôt chiffré. Choisissez un mot de passe : sans lui, les données sont irrécupérables.")
        code = util.interactive([*base, "init"])
        if code != 0:
            raise NoctisError(f"Création du dépôt impossible : {_RESTIC_ERRORS.get(code, f'restic a renvoyé le code {code}')}.")
    sources = [Path(item).expanduser().absolute() for item in include or [home]]
    missing = [str(item) for item in sources if not item.exists()]
    if missing:
        raise NoctisError(f"Introuvable : {', '.join(missing)}")
    excluded = [home / ".cache", home / ".local/share/Trash", home / ".local/share/containers", home / ".var/app/*/cache"]
    if not remote:
        excluded.append(repository)
    util.progress("Sauvegarde en cours…")
    command = [*base, "backup", "--json", "--exclude-caches", "--one-file-system", "--tag", "noctis"]
    for item in excluded:
        command += ["--exclude", item]
    code, result = _run_restic([*command, "--", *sources], quiet)
    if code == 3:
        warnings.append("Certains fichiers n'ont pas pu être lus : la sauvegarde est incomplète.")
    elif code != 0:
        raise NoctisError(f"Sauvegarde impossible : {_RESTIC_ERRORS.get(code, f'restic a renvoyé le code {code}')}.")
    return {"path": repository, "snapshot": result.get("snapshot_id"), "files": result.get("total_files_processed"),
            "bytes_added": result.get("data_added"), "sources": [str(item) for item in sources], "warnings": warnings}
