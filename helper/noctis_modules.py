"""Optional modules that need root: the kinds dnf, repo+dnf and archive of modules/SCHEMA.md.

The catalogue is installed with Noctis and owned by root; it is checked again here because it
decides which repositories and files the system trusts. Nothing is installed without one of:
a Fedora signature, a repository key with the expected fingerprint, a pinned SHA-256.
"""

import contextlib
import hashlib
import os
import re
import shutil
import stat
import subprocess
import syslog
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

import noctis_helper as core
from noctis_helper import HelperError, UsageError, log, ok, run
from noctis_system import dnf, dnf_error, exclusive

CATALOGUE = "/usr/share/noctis/modules"
KEYS = "/usr/share/noctis/keys/modules"
RECORD = "/var/lib/noctis/modules.json"
REPOS = "/etc/yum.repos.d"
ARCHIVES = "/opt/noctis"
LAUNCHERS = "/usr/local/share/applications"
DOWNLOADS = "/var/cache/noctis"

PACKAGE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]{0,120}")
HTTPS = re.compile(r"https://[A-Za-z0-9.-]+(?::\d{1,5})?/[A-Za-z0-9._~%/+@,=:-]*")
REPO_URL = re.compile(r"https://[A-Za-z0-9.-]+(?:/(?:[A-Za-z0-9._~%/+-]|\$releasever|\$basearch)*)?")
FINGERPRINT = re.compile(r"[0-9A-F]{40}|[0-9A-F]{64}")
SHA256 = re.compile(r"[0-9a-f]{64}")

MAX_DOWNLOAD = 8 << 30
MAX_EXTRACTED = 20 << 30
MAX_FILES = 200_000


# ------------------------------------------------------------------------------- catalogue


def load_module(identifier):
    core.valid_id(identifier, "Identifiant de module")
    source = core.path(CATALOGUE) / f"{identifier}.json"
    data = core.read_json(source)
    if not isinstance(data, dict):
        raise HelperError(f"Le module « {identifier} » n'existe pas.")
    core.require_trusted(source)
    if data.get("schema") != 1 or data.get("id") != identifier:
        raise HelperError(f"La fiche du module « {identifier} » est invalide (schema/id).")
    kind = data.get("kind")
    if kind in ("flatpak", "pipx", "docs"):
        raise HelperError("Ce module s'installe avec votre compte, sans droits d'administration : noctis module install " + identifier + ".")
    problem = _problem(data)
    if problem:
        raise HelperError(f"La fiche du module « {identifier} » est invalide ({problem}).")
    return data


def _matches(pattern, value):
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def _problem(data):
    """Name of the first unacceptable key, None when the description can be used."""
    packages = data.get("packages")
    if not isinstance(packages, list) or not all(_matches(PACKAGE, name) for name in packages):
        return "packages"
    if not isinstance(data.get("name"), str) or not data["name"].isprintable():
        return "name"
    kind = data.get("kind")
    if kind == "dnf":
        return None if packages else "packages"
    if kind == "repo+dnf":
        repositories = _repositories(data)
        if not packages or not repositories:
            return "repo"
        for repo in repositories:
            problem = _repo_problem(repo)
            if problem:
                return f"repo.{problem}"
        for swap in data.get("swap", []):
            if not isinstance(swap, dict) or not _matches(PACKAGE, swap.get("remove")) or not _matches(PACKAGE, swap.get("install")):
                return "swap"
        return None
    if kind == "archive":
        files = [data, *data.get("extra_files", [])]
        if not all(isinstance(item, dict) and _matches(HTTPS, item.get("url")) and _matches(SHA256, item.get("sha256")) for item in files):
            return "url/sha256"
        if data.get("format") == "rpm":
            return None if packages else "packages"
        if data.get("format") != "zip":
            return "format"
        if not re.fullmatch(rf"{ARCHIVES}/[a-z0-9][a-z0-9.-]{{0,60}}", str(data.get("install_dir"))):
            return "install_dir"
        program = data.get("exec")
        if not _matches(re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,200}"), program) or ".." in PurePosixPath(program).parts:
            return "exec"
        return None
    return "kind"


def _repositories(data):
    found = [data.get("repo"), *(data.get("extra_repos") or [])]
    return found if all(isinstance(repo, dict) for repo in found) else []


def _repo_problem(repo):
    if not _matches(re.compile(r"[a-z0-9][a-z0-9._-]{0,60}"), repo.get("id")) or repo["id"] in ("fedora", "updates", "updates-testing"):
        return "id"
    if not _matches(REPO_URL, repo.get("baseurl")):
        return "baseurl"
    if not isinstance(repo.get("name"), str) or not repo["name"].isprintable() or not 0 < len(repo["name"]) <= 100:
        return "name"
    if not _matches(re.compile(rf"file://{KEYS}/[a-z0-9][a-z0-9.-]*\.(asc|gpg)"), repo.get("gpgkey")):
        return "gpgkey"
    fingerprints = repo.get("fingerprints")
    if not isinstance(fingerprints, list) or not fingerprints or not all(_matches(FINGERPRINT, item) for item in fingerprints):
        return "fingerprints"
    if not isinstance(repo.get("repo_gpgcheck"), bool):
        return "repo_gpgcheck"
    include = repo.get("includepkgs", [])
    if not isinstance(include, list) or not all(_matches(re.compile(r"[A-Za-z0-9*][A-Za-z0-9._+*-]{0,120}"), item) for item in include):
        return "includepkgs"
    return None


# ------------------------------------------------------------------------- record, packages


def records():
    data = core.read_json(core.path(RECORD), {})
    return data if isinstance(data, dict) else {}


def save_record(identifier, entry):
    data = records()
    if entry is None:
        data.pop(identifier, None)
    else:
        data[identifier] = entry
    core.write_json(core.path(RECORD), data)


def is_installed(package):
    return ok(["rpm", "--quiet", "-q", "--whatprovides", package])


def present(packages):
    return {name for name in packages if is_installed(name)}


def install_packages(packages):
    try:
        dnf("install", *packages)
    except HelperError as error:
        raise dnf_error(error) from None


def remove_packages(packages):
    """Remove exactly what the module brought, and only when nothing else has come to need it."""
    if not packages:
        return
    test = run(["rpm", "-e", "--test", *packages], check=False, timeout=120)
    if test.returncode != 0:
        detail = "\n".join((test.stderr or test.stdout).strip().splitlines()[-12:])
        raise HelperError("D'autres logiciels utilisent maintenant ce module : il n'a pas été supprimé.", detail=detail)
    try:
        dnf("remove", *packages)
    except HelperError as error:
        raise dnf_error(error) from None


# ---------------------------------------------------------------------------- repositories


def key_fingerprints(source):
    """Fingerprint of every primary key in a file, as gpg sees them."""
    with tempfile.TemporaryDirectory(prefix="noctis-gpg-") as home:
        listing = run(
            ["gpg", "--homedir", home, "--batch", "--no-options", "--no-autostart", "--show-keys", "--with-colons", str(source)], timeout=30
        ).stdout
    found, primary = set(), False
    for line in listing.splitlines():
        fields = line.split(":")
        if fields[0] in ("pub", "sub"):
            primary = fields[0] == "pub"
        elif fields[0] == "fpr" and primary and len(fields) > 9:
            found.add(fields[9].upper())
            primary = False
    return found


def check_key(repo):
    source = core.path(repo["gpgkey"].removeprefix("file://"))
    if not source.is_file():
        raise HelperError(f"La clé du dépôt « {repo['name']} » est absente : {source}.")
    core.require_trusted(source)
    found = key_fingerprints(source)
    if found != set(repo["fingerprints"]):
        log(f"repository {repo['id']}: key fingerprints {sorted(found)} differ from the pinned ones", syslog.LOG_ERR)
        raise HelperError(f"L'empreinte de la clé du dépôt « {repo['name']} » n'est pas celle attendue : rien n'a été ajouté.")


def repo_file(repo_id):
    return core.path(REPOS) / f"noctis-module-{repo_id}.repo"


def render_repo(repo):
    lines = [
        "# Written by noctis-helper (noctis module install), removed with the last module that uses it.",
        f"[{repo['id']}]",
        f"name={repo['name']}",
        f"baseurl={repo['baseurl']}",
        "enabled=1",
        "gpgcheck=1",
        f"repo_gpgcheck={int(repo['repo_gpgcheck'])}",
        f"gpgkey={repo['gpgkey']}",
        "countme=0",
        "skip_if_unavailable=1",
    ]
    if repo.get("includepkgs"):
        lines.append("includepkgs=" + ",".join(repo["includepkgs"]))
    return "\n".join(lines) + "\n"


def drop_unused_repos(identifiers, owner):
    used = {repo for name, entry in records().items() if name != owner for repo in entry.get("repos", [])}
    for repo_id in identifiers:
        if repo_id not in used:
            repo_file(repo_id).unlink(missing_ok=True)


# -------------------------------------------------------------------------------- archives


def download(url, sha256, target):
    """Fetch over HTTPS as an unprivileged user into a file only root can read, then compare the
    hash before anything opens it."""
    with open(target, "xb") as handle:
        try:
            result = subprocess.run(
                [core.tool("curl") or "/usr/bin/curl", "-q", "--silent", "--show-error", "--fail", "--location", "--max-redirs", "5",
                 "--proto", "=https", "--proto-redir", "=https", "--tlsv1.2", "--connect-timeout", "30",
                 "--speed-limit", "1024", "--speed-time", "60", "--max-filesize", str(MAX_DOWNLOAD), "--", url],
                stdin=subprocess.DEVNULL, stdout=handle, stderr=subprocess.PIPE, env=core.ENVIRONMENT, cwd="/",
                user="nobody", group="nobody", extra_groups=[], check=False,
            )
        except OSError as error:
            raise HelperError(f"Téléchargement impossible ({error.strerror}).") from None
    if result.returncode != 0:
        detail = result.stderr.decode("utf-8", "replace").strip()[-300:]
        raise HelperError("Téléchargement impossible : vérifiez la connexion et le profil de sécurité.", detail=detail)
    with open(target, "rb") as handle:
        found = hashlib.file_digest(handle, "sha256").hexdigest()
    if found != sha256:
        log(f"{url}: SHA-256 {found}, expected {sha256}", syslog.LOG_ERR)
        raise HelperError("Le fichier téléchargé ne correspond pas à l'empreinte SHA-256 attendue : il a été supprimé.")


@contextlib.contextmanager
def private_directory(parent):
    parent = core.path(parent)
    core.ensure_directory(parent)
    directory = Path(tempfile.mkdtemp(prefix=".noctis-", dir=parent))
    try:
        yield directory
    finally:
        shutil.rmtree(directory, ignore_errors=True)


def extract_zip(archive, destination):
    """Unpack without the first path component. Links, absolute paths, parent references and
    anything that is not a plain file or directory refuse the whole archive."""
    with zipfile.ZipFile(archive) as bundle:
        members = bundle.infolist()
        if len(members) > MAX_FILES or sum(item.file_size for item in members) > MAX_EXTRACTED:
            raise HelperError("Archive refusée : contenu anormalement volumineux.")
        if shutil.disk_usage(destination).free < sum(item.file_size for item in members) * 11 // 10:
            raise HelperError("Espace disque insuffisant.")
        for item in members:
            mode = item.external_attr >> 16
            raw = item.filename
            parts = PurePosixPath(raw).parts
            kind = stat.S_IFMT(mode)
            if raw.startswith("/") or "\\" in raw or ".." in parts or not raw.isprintable() or kind not in (0, stat.S_IFREG, stat.S_IFDIR):
                raise HelperError("Archive refusée : elle contient un chemin ou un lien dangereux.")
            if len(parts) < 2:
                continue
            target = destination.joinpath(*parts[1:])
            (target if item.is_dir() else target.parent).mkdir(parents=True, exist_ok=True)
            if item.is_dir():
                continue
            with bundle.open(item) as source, open(target, "xb") as handle:
                shutil.copyfileobj(source, handle, 1 << 20)
            target.chmod(0o755 if mode & 0o111 else 0o644)
    for directory, _names, _files in os.walk(destination):
        os.chmod(directory, 0o755)


def desktop_entry(data):
    return (
        "[Desktop Entry]\nType=Application\n"
        f"Name={data['name']}\nExec={data['install_dir']}/{data['exec']}\nIcon=application-x-executable\nTerminal=false\n"
        "Categories=Development;\nX-Noctis-Module=" + data["id"] + "\n"
    )


def install_zip(data):
    destination = core.path(data["install_dir"])
    with private_directory(DOWNLOADS) as work, private_directory(ARCHIVES) as staging:
        download(data["url"], data["sha256"], work / "archive.zip")
        content = staging / "content"
        content.mkdir()
        try:
            extract_zip(work / "archive.zip", content)
        except (zipfile.BadZipFile, EOFError, OSError, NotImplementedError) as error:
            raise HelperError(f"Archive illisible ({type(error).__name__}).") from None
        program = content / data["exec"]
        if not program.is_file() or not os.access(program, os.X_OK):
            raise HelperError("Le programme annoncé est absent de l'archive.")
        previous = staging / "previous"
        if destination.exists():
            os.replace(destination, previous)
        try:
            os.replace(content, destination)
        except OSError:
            if previous.exists():
                os.replace(previous, destination)
            raise
    if not core.ROOT:
        ok(["restorecon", "-RF", str(destination)], timeout=300)
    core.atomic_write(core.path(LAUNCHERS) / f"noctis-{data['id']}.desktop", desktop_entry(data))


def missing_requirements(files):
    """Capabilities that the local RPM files need and that neither they nor the system provide."""
    names = [str(item) for item in files]
    strip = lambda text: {line.strip() for line in text.splitlines() if line.strip()}
    needed = strip(run(["rpm", "-qp", "--nosignature", "--requires", *names]).stdout)
    provided = {line.split(" ", 1)[0] for line in strip(run(["rpm", "-qp", "--nosignature", "--provides", *names]).stdout)}
    contained = strip(run(["rpm", "-qp", "--nosignature", "--list", *names]).stdout)
    found = []
    for capability in sorted(needed):
        name = capability.split(" ", 1)[0]
        if name.startswith(("rpmlib(", "config(")) or name in provided or name in contained:
            continue
        if not is_installed(capability if capability.startswith("(") else name):
            found.append(capability)
    return found


def install_rpm_files(data):
    """Dependencies come from the enabled repositories with their signatures checked. The pinned
    files are then installed alone, every repository disabled, so that skipping the signature
    check of an unsigned file cannot extend to any other package."""
    files = [{"url": data["url"], "sha256": data["sha256"]}, *data.get("extra_files", [])]
    with private_directory(DOWNLOADS) as work:
        local = []
        for index, item in enumerate(files):
            target = work / f"{index}.rpm"
            download(item["url"], item["sha256"], target)
            local.append(target)
        names = set(run(["rpm", "-qp", "--nosignature", "--qf", "%{NAME}\n", *map(str, local)]).stdout.split())
        if names != set(data["packages"]):
            raise HelperError("Les fichiers téléchargés ne sont pas les paquets annoncés.")
        needed = missing_requirements(local)
        if needed:
            install_packages(needed)
        try:
            dnf("--disable-repo=*", *([] if data.get("signed") else ["--no-gpgchecks"]), "install", *map(str, local))
        except HelperError as error:
            raise dnf_error(error) from None
        return needed


# ----------------------------------------------------------------------------------- verbs


def single_id(args):
    if len(args) != 1:
        raise UsageError("Indiquez l'identifiant d'un seul module.")
    return args[0]


def verb_install(args):
    identifier = single_id(args)
    with exclusive():
        data = load_module(identifier)
        done = records()
        clash = sorted(set(data.get("conflicts", [])) & set(done))
        if clash:
            raise HelperError("Supprimez d'abord : " + ", ".join(clash) + ".")
        entry = {"kind": data["kind"], "packages": data["packages"], "at": core.now(), "repos": [], "swaps": []}
        # A second installation must not forget what the first one had added.
        earlier = done.get(identifier, {})
        known = set(earlier.get("added", []))
        before = present(data["packages"]) - known
        if data["kind"] == "repo+dnf":
            _install_with_repositories(data, entry, earlier)
        else:
            if data["kind"] == "archive" and data["format"] == "rpm":
                install_rpm_files(data)
            elif data["packages"]:
                install_packages(data["packages"])
            if data["kind"] == "archive" and data["format"] == "zip":
                install_zip(data)
                entry["install_dir"] = data["install_dir"]
        missing = sorted(set(data["packages"]) - present(data["packages"]))
        if missing:
            raise HelperError("Paquets absents après l'installation : " + ", ".join(missing) + ".")
        entry["added"] = sorted(set(data["packages"]) - before)
        save_record(identifier, entry)
        log(f"module {identifier} installed, packages added: {' '.join(entry['added'])}")
        return {"module": identifier, "installed": True, "added": entry["added"], "reboot_required": bool(data.get("reboot")), "steps": data.get("steps", [])}


def _install_with_repositories(data, entry, earlier):
    repositories = _repositories(data)
    for repo in repositories:
        check_key(repo)
    entry["repos"] = [repo["id"] for repo in repositories]
    entry["swaps"] = list(earlier.get("swaps", []))
    fresh = [repo["id"] for repo in repositories if not repo_file(repo["id"]).exists()]
    try:
        for repo in repositories:
            core.atomic_write(repo_file(repo["id"]), render_repo(repo))
        for swap in data.get("swap", []):
            if is_installed(swap["remove"]) and not ok(["rpm", "--quiet", "-q", swap["install"]]):
                dnf("swap", swap["remove"], swap["install"])
                entry["swaps"].append(swap)
        dnf("install", *data["packages"])
    except HelperError as error:
        undo_swaps([swap for swap in entry["swaps"] if swap not in earlier.get("swaps", [])])
        drop_unused_repos(fresh, data["id"])
        raise dnf_error(error) from None


def undo_swaps(swaps):
    for swap in reversed(swaps):
        if ok(["rpm", "--quiet", "-q", swap["install"]]) and dnf("swap", swap["install"], swap["remove"], check=False).returncode != 0:
            raise HelperError(f"Le paquet d'origine {swap['remove']} n'a pas pu être remis en place.")


def verb_remove(args):
    identifier = core.valid_id(single_id(args), "Identifiant de module")
    with exclusive():
        entry = records().get(identifier)
        if not isinstance(entry, dict):
            raise HelperError("Ce module n'a pas été installé par Noctis : ses paquets appartiennent au système.")
        added = [name for name in entry.get("added", []) if _matches(PACKAGE, name) and ok(["rpm", "--quiet", "-q", name])]
        remove_packages(added)
        undo_swaps([swap for swap in entry.get("swaps", []) if _matches(PACKAGE, swap.get("remove")) and _matches(PACKAGE, swap.get("install"))])
        directory = str(entry.get("install_dir", ""))
        if re.fullmatch(rf"{ARCHIVES}/[a-z0-9][a-z0-9.-]{{0,60}}", directory):
            shutil.rmtree(core.path(directory), ignore_errors=True)
            (core.path(LAUNCHERS) / f"noctis-{identifier}.desktop").unlink(missing_ok=True)
        save_record(identifier, None)
        drop_unused_repos([repo for repo in entry.get("repos", []) if re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,60}", str(repo))], identifier)
        log(f"module {identifier} removed")
        return {"module": identifier, "installed": False, "removed": added}
