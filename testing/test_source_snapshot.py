"""Exercise the release source list with Git's real index and a private local file."""

import importlib.util
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    "release_package", Path(__file__).resolve().parents[1] / "scripts/release_package.py"
)
if spec is None or spec.loader is None:
    raise SystemExit("could not load scripts/release_package.py")
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)


class SourceSnapshotTest(unittest.TestCase):
    def test_plugin_inputs_are_available_offline_without_untracked_files(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work) / "checkout"
            root.mkdir()
            inputs = [
                "examples/mcp-bridge/yapfast-plugin.json",
                "examples/media-picker/yapfast-plugin.json",
                "plugins/ping/plugin.js",
                "plugins/signature/yapfast-plugin.json",
                "sdk/src/generated.ts",
                "schemas/yapfast-plugin.schema.json",
                ".config/nextest.toml",
                "Cargo.lock",
            ]
            for name in inputs:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(name)

            def git(*args):
                subprocess.run(["git", *args], cwd=root, check=True, timeout=30)

            git("init", "-q")
            git("add", "--", *inputs)
            git(
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.org",
                "commit",
                "--no-gpg-sign",
                "-qm",
                "fixtures",
            )
            (root / "plugins/ping/notes.txt").write_text("untracked notes")
            output = Path(work) / "source.zip"
            with patch.object(release, "ROOT", root):
                self.assertFalse(
                    release.source_snapshot({"packages": []}, "test", Path(work), output)
                )
            with zipfile.ZipFile(output) as archive:
                self.assertEqual(
                    set(archive.namelist()), {"test-source/" + name for name in inputs}
                )
                for name in inputs:
                    self.assertEqual(archive.read("test-source/" + name), name.encode())
                self.assertEqual(len({info.date_time for info in archive.infolist()}), 1)
