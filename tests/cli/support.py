"""Temporary installation tree and account for the CLI tests.

Nothing outside the temporary directory is read or written, except the shipped profiles, templates
and definitions of this repository, which are copied in. PATH only holds the fakes that a test asks for.
"""
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPOSITORY = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPOSITORY / "cli"))
sys.dont_write_bytecode = True

from noctis import cli  # noqa: E402

# The first bytes of each format: enough for the detection by content.
PNG = b"\x89PNG\r\n\x1a\n" + bytes(24)
MP4 = b"\0\0\0\x20ftypisom\0\0\x02\0isomiso2avc1mp41"
GIF = b"GIF89a\x01\0\x01\0\0\0\0;"

COPIES = {"profiles/graphics": "profiles/graphics", "profiles/security": "profiles/security", "desktop/themes/templates": "theme/templates",
          "modules": "modules", "editions": "editions", "desktop/hyprland/sessions": "hypr/sessions"}


class Case(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="noctis-test-"))
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        self.prefix, self.home, self.bin = self.root / "system", self.root / "home", self.root / "bin"
        for directory in (self.prefix / "etc/noctis", self.prefix / "run/noctis", self.prefix / "usr/libexec/noctis", self.home, self.bin,
                          self.root / "runtime"):
            directory.mkdir(parents=True)
        self.share = self.prefix / "usr/share/noctis"
        for source, target in COPIES.items():
            if (REPOSITORY / source).is_dir():
                shutil.copytree(REPOSITORY / source, self.share / target)
        self.wallpaper = self.share / "wallpapers/noctis-test.png"
        self.wallpaper.parent.mkdir(parents=True)
        self.wallpaper.write_bytes(PNG)
        environment = {"HOME": str(self.home), "NOCTIS_PREFIX": str(self.prefix), "PATH": str(self.bin),
                       "XDG_RUNTIME_DIR": str(self.root / "runtime"), "LANG": "C.UTF-8"}
        patcher = mock.patch.dict(os.environ, environment, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)

    @property
    def config(self):
        return self.home / ".config/noctis"

    @property
    def generated(self):
        return self.config / "generated"

    def ordinary_user(self):
        """The suite may run as root; some rules only exist for an ordinary account."""
        for name in ("geteuid", "getuid"):
            patcher = mock.patch(f"os.{name}", return_value=1000)
            patcher.start()
            self.addCleanup(patcher.stop)

    def borrow(self, *programs):
        """Make a few real programs available to the fakes."""
        for name in programs:
            if not (self.bin / name).exists():
                (self.bin / name).symlink_to(f"/usr/bin/{name}")

    def program(self, name, body, interpreter="/bin/bash"):
        """Install a fake program. A shell fake logs its arguments to <name>.log, one call per line."""
        file = self.bin / name
        log = f'printf "%s\\n" "$*" >> "{self.root}/{name}.log"\n' if interpreter.endswith("sh") else ""
        file.write_text(f"#!{interpreter}\n{log}{body}\n", "utf-8")
        file.chmod(0o755)
        return file

    def helper(self, group, document, code=0):
        """Fake root helper: prints a document and returns a code."""
        file = self.prefix / f"usr/libexec/noctis/noctis-helper-{group}"
        file.write_text(f"#!/bin/bash\nprintf '%s\\n' \"$*\" >> '{self.root}/helper-{group}.log'\n"
                        f"cat <<'END'\n{json.dumps(document)}\nEND\nexit {code}\n", "utf-8")
        file.chmod(0o755)
        self.borrow("cat")

    def calls(self, name):
        try:
            return (self.root / f"{name}.log").read_text("utf-8").splitlines()
        except FileNotFoundError:
            return []

    def noctis(self, *arguments):
        """Run a command in this process. Returns (exit code, stdout, stderr)."""
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main([str(item) for item in arguments])
        return code, out.getvalue(), err.getvalue()

    def ask(self, *arguments, code=0):
        """Run a command with --json, check its exit code and return the document."""
        result, out, err = self.noctis(*arguments, "--json")
        self.assertEqual(result, code, f"noctis {arguments}: {out}{err}")
        self.assertEqual(len(out.splitlines()), 1, "exactly one JSON document is expected on stdout")
        document = json.loads(out)
        self.assertIs(document["ok"], code == 0)
        if code:
            self.assertTrue(document["error"])
        return document

    def write_profile(self, identifier, **fields):
        file = self.config / f"profiles/{identifier}.json"
        file.parent.mkdir(parents=True, exist_ok=True)
        document = {"schema": 1, "id": identifier, "name": identifier.title(), **fields}
        file.write_text(json.dumps(document), "utf-8")
        return document

    def tree(self, directory=None):
        directory = directory or self.generated
        return {str(file.relative_to(directory)): file.read_bytes() for file in sorted(directory.rglob("*")) if file.is_file()}
