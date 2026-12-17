#!/usr/bin/python3
"""Check modules/*.json against modules/SCHEMA.md.

    python3 security/check_modules.py [--online]

Offline: keys, types, French typography of the fields shown to the user, key fingerprints (needs
gpg) and lock files. --online also asks the Fedora and third-party repositories (needs dnf5),
Flathub and GitHub whether everything that a module names still exists. Nothing is installed.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODULES = ROOT / "modules"
KEYS = ROOT / "system/rootfs/usr/share/noctis/keys/modules"
INSTALLED_KEYS = "file:///usr/share/noctis/keys/modules/"

CATEGORIES = {
    "browser": "Navigateurs", "communication": "Communication", "privacy": "Vie privée", "security": "Analyse et sécurité",
    "dev": "Développement", "database": "Bases de données", "media": "Multimédia", "creative": "Création", "office": "Bureautique",
    "gaming": "Jeux", "ai": "IA locale", "hardware": "Matériel", "desktop": "Bureau",
}
SCOPES = {"dnf": "system", "repo+dnf": "system", "archive": "system", "flatpak": "user", "pipx": "user", "docs": "none"}
COMMON = {"schema", "id", "name", "category", "category_label", "description", "kind", "scope", "packages", "source", "size_hint", "risk", "homepage"}
OPTIONAL = {"steps", "reboot", "conflicts"}
SPECIFIC = {  # kind: (required, allowed)
    "dnf": (set(), set()),
    "repo+dnf": ({"repo", "gpg_fingerprint"}, {"extra_repos", "swap"}),
    "flatpak": ({"gpg_fingerprint", "flathub_verified"}, set()),
    "pipx": ({"version", "lock", "command"}, set()),
    "archive": ({"url", "sha256", "version", "format"}, {"install_dir", "exec", "signed", "extra_files", "requires"}),
    "docs": ({"steps"}, set()),
}
REPO = {"id", "name", "baseurl", "gpgkey", "gpgkey_url", "fingerprints", "repo_gpgcheck"}
FINGERPRINT = re.compile(r"[0-9A-F]{40}")
SHA256 = re.compile(r"[0-9a-f]{64}")
RPM = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]*")
FLATHUB = re.compile(r"[A-Za-z_][\w-]*(\.[A-Za-z_][\w-]*){2,}")
HTTPS = re.compile(r"https://[^\s\"'<>]+")


def fingerprints(source):
    with tempfile.TemporaryDirectory() as home:
        out = subprocess.run(["gpg", "--homedir", home, "--batch", "--show-keys", "--with-colons", source], capture_output=True, text=True, check=True).stdout
    found, primary = [], False
    for fields in (line.split(":") for line in out.splitlines()):
        if fields[0] in ("pub", "sub"):
            primary = fields[0] == "pub"
        elif fields[0] == "fpr" and primary:
            found.append(fields[9])
            primary = False
    return found


def repositories(module):
    return [module["repo"], *module.get("extra_repos", [])] if "repo" in module else []


def check_repo(repo):
    if set(repo) - REPO - {"includepkgs"} or REPO - set(repo):
        yield f"repository keys: {sorted(set(repo) ^ REPO)}"
        return
    if not HTTPS.fullmatch(repo["baseurl"]) or not HTTPS.fullmatch(repo["gpgkey_url"]):
        yield "repository URL is not HTTPS"
    if not repo["gpgkey"].startswith(INSTALLED_KEYS):
        yield "gpgkey is not a key shipped by Noctis"
        return
    key = KEYS / repo["gpgkey"].removeprefix(INSTALLED_KEYS)
    if not key.is_file():
        yield f"missing key file {key.name}"
    elif shutil.which("gpg") and sorted(fingerprints(key)) != sorted(repo["fingerprints"]):
        yield f"fingerprints of {key.name} differ: {fingerprints(key)}"


def check_lock(module):
    file = MODULES / module["lock"]
    if not file.is_file():
        yield f"missing lock {module['lock']}"
        return
    lock = tomllib.loads(file.read_text(encoding="utf-8"))
    names = {item["name"]: item.get("version") for item in lock["packages"]}
    if names.get(module["packages"][0]) != module["version"]:
        yield f"the lock has version {names.get(module['packages'][0])}"
    for item in lock["packages"]:
        files = item.get("wheels") or [item.get("archive") or item.get("sdist") or {}]
        if not all(SHA256.fullmatch(entry.get("hashes", {}).get("sha256", "")) and entry.get("url", "").startswith("https://files.pythonhosted.org/") for entry in files):
            yield f"{item['name']}: file without a SHA-256 or not from PyPI"


def check(path, module):
    kind = module.get("kind")
    if kind not in SPECIFIC:
        yield f"unknown kind {kind!r}"
        return
    required, allowed = SPECIFIC[kind]
    if missing := (COMMON | required) - set(module):
        yield f"missing keys {sorted(missing)}"
        return
    if unknown := set(module) - COMMON - OPTIONAL - required - allowed:
        yield f"unknown keys {sorted(unknown)}"
    if module["schema"] != 1 or module["id"] != path.stem or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,40}", module["id"]):
        yield "schema or id"
    if CATEGORIES.get(module["category"]) != module["category_label"]:
        yield "category or category_label"
    if module["scope"] != SCOPES[kind]:
        yield f"scope should be {SCOPES[kind]}"
    if not HTTPS.fullmatch(module["homepage"]):
        yield "homepage is not HTTPS"
    texts = [module[key] for key in ("name", "description", "source", "size_hint", "risk")] + module.get("steps", [])
    for text in texts:
        if not isinstance(text, str) or not text.strip() or not text.isprintable():
            yield f"unusable text {text!r}"
    for key in ("description", "risk"):
        if not module[key].endswith("."):
            yield f"{key} does not end with a full stop"
    pattern = {"flatpak": FLATHUB}.get(kind, RPM)
    if not all(isinstance(name, str) and pattern.fullmatch(name) for name in module["packages"]) or bool(module["packages"]) == (kind == "docs"):
        yield "packages"
    for key in ("gpg_fingerprint",):
        if key in module and not FINGERPRINT.fullmatch(module[key]):
            yield key
    if kind == "repo+dnf":
        for repo in repositories(module):
            yield from check_repo(repo)
        if module["gpg_fingerprint"] not in module["repo"]["fingerprints"]:
            yield "gpg_fingerprint is not a key of the repository"
    if kind == "flatpak" and module["gpg_fingerprint"] != FLATHUB_KEY:
        yield "gpg_fingerprint is not the key of flathub.flatpakrepo"
    if kind == "pipx":
        yield from check_lock(module)
    if kind == "archive":
        for item in [module, *module.get("extra_files", [])]:
            if not HTTPS.fullmatch(item["url"]) or not SHA256.fullmatch(item["sha256"]):
                yield "url or sha256"
        if module["format"] == "zip" and (not module.get("install_dir", "").startswith("/opt/noctis/") or not module.get("exec")):
            yield "install_dir or exec"
        if module["format"] == "rpm" and not isinstance(module.get("signed"), bool):
            yield "signed"


def flathub_key():
    for line in (KEYS / "flathub.flatpakrepo").read_text(encoding="utf-8").splitlines():
        if line.startswith("GPGKey="):
            import base64
            with tempfile.NamedTemporaryFile(delete_on_close=False) as key:
                key.write(base64.b64decode(line.removeprefix("GPGKey=")))
                key.close()
                return fingerprints(key.name)[0]
    return ""


def online(modules):
    """Ask every source whether what the modules name exists today."""
    wanted = {}
    for module in modules:
        if module["kind"] == "repo+dnf":
            key = json.dumps(repositories(module), sort_keys=True)
            wanted.setdefault(key, {}).update({name: module["id"] for name in module["packages"]})
        elif module["kind"] in ("dnf", "archive"):
            names = module.get("requires", []) if module.get("format") == "rpm" else module["packages"]
            wanted.setdefault("[]", {}).update({name: module["id"] for name in names})
    for repos, packages in wanted.items():
        with tempfile.TemporaryDirectory() as directory:
            for repo in json.loads(repos):
                key = KEYS / repo["gpgkey"].removeprefix(INSTALLED_KEYS)
                Path(directory, f"{repo['id']}.repo").write_text(
                    f"[{repo['id']}]\nname={repo['name']}\nbaseurl={repo['baseurl']}\ngpgcheck=1\nrepo_gpgcheck={int(repo['repo_gpgcheck'])}\n"
                    f"gpgkey=file://{key}\ncountme=0\n" + (f"includepkgs={','.join(repo['includepkgs'])}\n" if "includepkgs" in repo else ""), encoding="utf-8")
            where = [f"--setopt=reposdir=/usr/share/dnf5/repos.d,/etc/yum.repos.d,{directory}"] if json.loads(repos) else []
            out = subprocess.run(["dnf5", "-y", "-q", *where, "repoquery", "--arch=x86_64", "--arch=noarch", "--qf", "%{name}\n", *packages], capture_output=True, text=True)
        for name in sorted(set(packages) - set(out.stdout.split())):
            yield f"{packages[name]}: no package {name} ({out.stderr.strip()[-200:]})"
    for module in modules:
        urls = []
        if module["kind"] == "flatpak":
            urls = [("GET", f"https://flathub.org/api/v2/appstream/{name}") for name in module["packages"]]
        elif module["kind"] == "archive":
            urls = [("HEAD", item["url"]) for item in [module, *module.get("extra_files", [])]]
        for method, url in urls:
            try:
                urllib.request.urlopen(urllib.request.Request(url, method=method, headers={"User-Agent": "curl/8"}), timeout=60).close()
            except (urllib.error.URLError, TimeoutError) as error:
                yield f"{module['id']}: {url}: {error}"
        if module["kind"] == "flatpak":
            url = f"https://flathub.org/api/v2/verification/{module['packages'][0]}/status"
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "curl/8"}), timeout=60) as answer:
                if json.load(answer)["verified"] != module["flathub_verified"]:
                    yield f"{module['id']}: flathub_verified is out of date"


parser = argparse.ArgumentParser(description="Check the optional modules.")
parser.add_argument("--online", action="store_true", help="also query the repositories")
options = parser.parse_args()
FLATHUB_KEY = flathub_key() if shutil.which("gpg") else "6E5C05D979C76DAF93C081354184DD4D907A7CAE"
problems, documents = [], []
for source in sorted(MODULES.glob("*.json")):
    raw = source.read_bytes()
    document = json.loads(raw)
    documents.append(document)
    problems += [f"{source.name}: {problem}" for problem in check(source, document)]
    if b"\r" in raw:
        problems.append(f"{source.name}: CRLF line endings")
identifiers = {document["id"] for document in documents}
problems += [f"{document['id']}: conflicts with unknown {sorted(set(document['conflicts']) - identifiers)}" for document in documents if set(document.get("conflicts", [])) - identifiers]
if options.online and not problems:
    problems += online(documents)
print("\n".join(problems) or f"{len(documents)} modules: ok" + (" (online)" if options.online else ""))
sys.exit(bool(problems))
