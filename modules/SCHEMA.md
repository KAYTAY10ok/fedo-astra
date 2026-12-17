# Optional modules: file format

One JSON file per module, `modules/<id>.json`, installed in `/usr/share/noctis/modules/`.
Consumers read `*.json` at the top level of that directory only (`locks/` holds lock files).
Text shown to the user is French; keys and identifiers are English. Nothing here is ever
preselected: a module is installed only by `noctis module install <id>`.

`python3 security/check_modules.py` validates every file (`--online` also queries the repositories).

## Common keys (all required)

| Key | Type | Meaning |
| --- | --- | --- |
| `schema` | `1` | format version |
| `id` | string | `^[a-z0-9][a-z0-9-]{0,40}$`, equal to the file name |
| `name` | string | display name |
| `category` | string | one of the ids of the table below |
| `category_label` | string | French label of that category, ready to display |
| `description` | string | what it does, one or two sentences |
| `kind` | string | `dnf`, `repo+dnf`, `flatpak`, `pipx`, `archive`, `docs` |
| `scope` | string | `system`: done by `noctis-helper-module` as root. `user`: done by the CLI as the calling user, never through the helper. `none`: nothing to run (`docs`) |
| `packages` | array | RPM names, Flathub application ids, or exactly one PyPI name (see "Kinds") |
| `source` | string | where the bytes come from, in words: show it before installing |
| `size_hint` | string | order of magnitude of the download |
| `risk` | string | honest French note: show it before installing |
| `homepage` | string | `https://` URL |

Categories: `browser` Navigateurs, `communication` Communication, `privacy` Vie privée,
`security` Analyse et sécurité, `dev` Développement, `database` Bases de données,
`media` Multimédia, `creative` Création, `office` Bureautique, `gaming` Jeux,
`ai` IA locale, `hardware` Matériel, `desktop` Bureau.

## Optional common keys

| Key | Type | Meaning |
| --- | --- | --- |
| `steps` | array of strings | what the user has to do by hand. `docs`: the whole procedure. Other kinds: show after a successful installation |
| `reboot` | bool | a reboot is needed after the installation (default `false`) |
| `conflicts` | array of ids | modules that must be removed first |
| `requires` | array of strings | Fedora RPM names that the files of an `archive` need and do not declare. Install them first, with a normal `dnf5 install` and its signature checks. They are not part of `packages` |

## Kinds

### `dnf` (scope `system`)
`dnf5 install <packages>` from the Fedora repositories that are already enabled.

### `repo+dnf` (scope `system`)
Adds one or more repositories, then installs `packages`.

* `repo`: object, see below. `extra_repos`: array of the same objects (may be absent).
* `gpg_fingerprint`: 40 upper-case hex digits without spaces: the key to show to the user.
* `swap`: optional array of `{"remove": "a", "install": "b"}`, run as `dnf5 swap a b` before
  `packages` are installed (and in the opposite direction on removal).

Repository object, all keys required unless noted:

```json
{"id": "librewolf", "name": "LibreWolf",
 "baseurl": "https://repo.librewolf.net",
 "gpgkey": "file:///usr/share/noctis/keys/modules/librewolf.asc",
 "gpgkey_url": "https://repo.librewolf.net/pubkey.gpg",
 "fingerprints": ["662E3CDD6FE329002D0CA5BB40339DD82B12EF16"],
 "repo_gpgcheck": true,
 "includepkgs": ["librewolf"]}
```

* `baseurl` may contain the DNF variables `$releasever` and `$basearch`.
* `gpgkey` is **always** a local file shipped by Noctis, checked against the publisher when the
  release was made. `gpgkey_url` is provenance information only: never fetch a key from it.
* `fingerprints`: the exact set of primary keys in that file. The helper recomputes it before
  writing the repository (`gpg --show-keys --with-colons`, `fpr` line that follows each `pub`)
  and refuses to continue when it differs.
* `repo_gpgcheck: false` means that the publisher does not let DNF verify the metadata; packages are still
  verified (`gpgcheck=1` is not optional and therefore has no key here).
* `includepkgs` (optional): written to the repository so that it can never replace another package.
* Write `/etc/yum.repos.d/noctis-module-<repo id>.repo` with the section name `[<repo id>]`,
  `enabled=1`, `gpgcheck=1`, `countme=0`, `skip_if_unavailable=1`. Several modules can share a
  repository (`rpmfusion-*`): remove the file only when no other installed module lists it.

### `flatpak` (scope `user`)
`flatpak install --user --noninteractive flathub <packages>`. The remote is created once with
`flatpak remote-add --user --if-not-exists --from flathub /usr/share/noctis/keys/modules/flathub.flatpakrepo`
(that file embeds the key). Keys: `gpg_fingerprint` (Flathub's key) and `flathub_verified`:
`true` when Flathub has verified that the publisher is the author, `false` when the package is
maintained by someone else: say it to the user. Removal: `flatpak uninstall --user <packages>`.

### `pipx` (scope `user`)
`packages` has one PyPI name, `version` the pinned version, `lock` a file name relative to this
directory. The lock is a standard `pylock.toml` with the URL and SHA-256 of every wheel,
dependencies included, for Python 3.15 on x86_64:

```
pipx install <packages[0]> --lock /usr/share/noctis/modules/<lock>
```

Never install without the lock. Removal: `pipx uninstall <packages[0]>`. Key `command`: the main
executable, in `~/.local/bin`.

### `archive` (scope `system`)
Files pinned by hash. `url`, `sha256` (64 lower-case hex digits), `version`, `format`:

* `format: "zip"`: extract `url` to `install_dir` (always below `/opt/noctis/`), dropping the first
  path component; `packages` are Fedora RPMs needed at run time; `exec` is the program to start,
  relative to `install_dir`. Remove `install_dir` to uninstall. Reject absolute paths, `..`, and
  symbolic links while extracting; everything ends up owned by root.
* `format: "rpm"`: `url` and every `extra_files[]` entry (`{"url", "sha256"}`) are RPM files;
  verify each hash, then give all the local files to one `dnf5 install`. `packages` are the
  names of the installed RPMs, to detect and remove the module. `signed: false` means that the RPM
  files carry no signature: the pinned hash is then the only protection, and DNF needs
  `--no-gpgchecks` **for these local files only**.

The download goes to a private directory, over HTTPS (redirects only to HTTPS), and is hashed
before anything else reads it.

### `docs` (scope `none`)
Nothing is installed. `steps` explains how to do it and where the limits are. `install` and
`remove` must print the steps and succeed without doing anything; `docs` modules are never
reported as installed.

## Detecting an installed module

| Kind | Installed when |
| --- | --- |
| `dnf`, `repo+dnf`, `archive` with `format: "rpm"` | `rpm -q` succeeds for all `packages` |
| `archive` with `format: "zip"` | `install_dir/exec` exists |
| `flatpak` | `flatpak info --user <id>` succeeds |
| `pipx` | `~/.local/share/pipx/venvs/<name>` exists |

Removal of `dnf` kinds only removes `packages`. Skip the packages that the system already had
before the module was installed (the helper records them).
