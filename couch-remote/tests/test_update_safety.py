import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import update  # noqa: E402
from tests.test_update import github_zip  # noqa: E402


class UpdateSafety(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root, self.zip = Path(d.name) / "Couch", Path(d.name) / "u.zip"
        self.remote = self.root / "couch-remote"
        self.cache = self.remote / "cache"
        self.cache.mkdir(parents=True)
        (self.remote / "server.py").write_text("old")
        (self.cache / "version").write_text("old111")

    def test_failed_copy_rolls_back(self):
        github_zip(self.zip, {"couch-remote/server.py": "new", "couch-remote/added.py": "x"})
        copy2 = shutil.copy2
        with mock.patch.object(update, "imports_cleanly", return_value=True), mock.patch.object(shutil, "copy2") as copy:
            def fail_on_third(*args):
                if copy.call_count == 3:
                    raise OSError("copy failed")
                return copy2(*args)

            copy.side_effect = fail_on_third
            self.assertIsNone(update.apply(self.root, self.zip, "abc123"))
            self.assertEqual(copy.call_count, 4)
        self.assertEqual((self.remote / "server.py").read_text(), "old")
        self.assertFalse((self.remote / "added.py").exists())
        self.assertEqual(update.installed_sha(self.root), "old111")
        self.assertFalse((self.cache / "previous.json").exists())

    def test_recover_rolls_back_unfinished_update(self):
        backup = self.cache / "previous" / "couch-remote"
        backup.mkdir(parents=True)
        (backup / "server.py").write_text("old")
        (self.remote / "server.py").write_text("new")
        (self.remote / "added.py").write_text("x")
        (self.cache / "previous.json").write_text(json.dumps({
            "from": "old111", "to": "abc123", "added": ["couch-remote/added.py"], "done": False,
        }))
        self.assertTrue(update.recover(self.root))
        self.assertEqual((self.remote / "server.py").read_text(), "old")
        self.assertFalse((self.remote / "added.py").exists())
        self.assertEqual(update.installed_sha(self.root), "old111")
        self.assertFalse(update.recover(self.root))

    def test_archive_for_another_commit_is_refused(self):
        github_zip(self.zip, {"couch-remote/server.py": "new"})
        with mock.patch.object(update, "imports_cleanly") as imports:
            self.assertIsNone(update.apply(self.root, self.zip, "def456"))
        imports.assert_not_called()
        self.assertEqual((self.remote / "server.py").read_text(), "old")
