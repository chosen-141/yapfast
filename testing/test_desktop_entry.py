"""Launch the generated desktop entry without changing the user's launcher."""

import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTALL = ROOT / "scripts/install-desktop-entry"
APP_ID = "io.github.yapfast.Yapfast"


@unittest.skipUnless(sys.platform == "linux" and shutil.which("gio"), "needs Linux and GIO")
class DesktopEntryTest(unittest.TestCase):
    def test_open_link(self):
        for name in ("yapfast", "My builds/Yapfast & Co|beta", '50% $cash `tick` "quote" \\test'):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                executable = root / name
                executable.parent.mkdir(exist_ok=True)
                executable.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$RESULT"\n')
                executable.chmod(0o755)
                result = root / "result"
                env = dict(os.environ, XDG_DATA_HOME=tmp, RESULT=str(result))
                subprocess.run([INSTALL, executable], env=env, check=True, timeout=10)
                entry = root / "applications" / f"{APP_ID}.desktop"
                if shutil.which("desktop-file-validate"):
                    subprocess.run(["desktop-file-validate", entry], check=True, timeout=10)
                link = "yapfast://open/test?room=abc%20def"
                subprocess.run(["gio", "launch", entry, link], env=env, check=True, timeout=10)
                for _ in range(100):
                    if result.exists() and result.read_text():
                        break
                    time.sleep(0.02)
                self.assertEqual(result.read_text().splitlines(), ["--open-link", link])

    def test_bad_path_leaves_the_installed_entry_alone(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            entry = root / "applications" / f"{APP_ID}.desktop"
            entry.parent.mkdir()
            entry.write_text("previous entry")
            for invalid in (root, root / "missing", root / "two\nlines"):
                if "\n" in invalid.name:
                    invalid.touch(mode=0o755)
                result = subprocess.run(
                    [INSTALL, invalid],
                    env=dict(os.environ, XDG_DATA_HOME=tmp),
                    check=False,
                    timeout=10,
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(entry.read_text(), "previous entry")
