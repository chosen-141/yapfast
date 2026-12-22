"""Catalog conflicts must be resolved before an update overwrites any translations."""

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class CatalogTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.script = self.root / "scripts/i18n"
        self.script.parent.mkdir()
        shutil.copyfile(Path(__file__).resolve().parents[1] / "scripts/i18n", self.script)
        (self.root / "src").mkdir()
        (self.root / "src/window.rs").write_text(
            'tr("Open"); tr_ctx("state", "Open"); trn("item", "items", n);'
        )
        self.translations = self.root / "assets/translations"
        self.catalog = self.translations / "de/LC_MESSAGES/yapfast-ui.po"
        self.invoke("update", "de", success=True)

    def invoke(self, *args, success=False):
        run = subprocess.run(
            [sys.executable, self.script, *args],
            capture_output=True,
            text=True,
            check=False,
            timeout=20,
        )
        self.assertEqual(run.returncode == 0, success, run.stdout + run.stderr)
        return run.stderr

    def test_conflicting_translations_leave_every_file_untouched(self):
        with self.catalog.open("a") as stream:
            stream.write('\nmsgid ""\n"Op"\n"en"\nmsgstr "Öffnen"\n')
        template = self.translations / "yapfast-ui.pot"
        template.write_text("previous template")
        before = {p: p.read_bytes() for p in self.translations.rglob("*") if p.is_file()}
        for args in [("check",), ("update",), ("update", "de"), ("todo", "de")]:
            with self.subTest(args=args):
                message = self.invoke(*args)
                self.assertIn("yapfast-ui.po:", message)
                self.assertIn("Open", message)
                self.assertNotIn("Traceback", message)
                self.assertEqual(
                    {p: p.read_bytes() for p in self.translations.rglob("*") if p.is_file()},
                    before,
                )

    def test_duplicate_plural_slot_and_missing_separator(self):
        source = self.catalog.read_text()
        for line in ['msgstr[1] "alternative"', 'msgid "second"']:
            self.catalog.write_text(source.replace('msgstr[1] ""', 'msgstr[1] ""\n' + line))
            self.assertIn("yapfast-ui.po:", self.invoke("update", "de"))
            self.assertIn(line, self.catalog.read_text())

    def test_contexts_are_distinct_and_other_languages_are_independent(self):
        bad = self.translations / "fr/LC_MESSAGES/yapfast-ui.po"
        bad.parent.mkdir(parents=True)
        bad.write_text('msgid "A"\nmsgstr "B"\n\nmsgid "A"\nmsgstr "C"\n')
        source = self.catalog.read_text().replace(
            'msgid "Open"\nmsgstr ""', 'msgid "Open"\nmsgstr "Öffnen"', 1
        )
        self.catalog.write_text(source)
        self.invoke("update", "de", success=True)
        self.assertEqual(self.catalog.read_text(), source)
