import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import server  # noqa: E402


class UpdateScreen(unittest.TestCase):
    def test_the_main_copy_never_updates_itself(self):
        with mock.patch.object(server, "VERSION", "dev"), mock.patch.object(server.update, "check") as check:
            self.assertIn("main copy", server.update_now("check"))
        check.assert_not_called()

    def test_check_restarts_only_when_files_changed(self):
        for changed in (True, False):
            with (mock.patch.object(server, "VERSION", "abc1234"), mock.patch.object(server.update, "check", return_value=changed),
              mock.patch.object(server, "running_window", return_value=0), mock.patch.dict(server.STREAM, on=False),
                  mock.patch.object(server.threading, "Timer") as timer):
                server.update_now("check")
            self.assertEqual(timer.called, changed)

    def test_never_restarts_under_a_game_or_stream(self):
        with (mock.patch.object(server, "VERSION", "abc1234"), mock.patch.object(server, "running_window", return_value=7),
              mock.patch.object(server.update, "check") as check):
            self.assertIn("Close the game", server.update_now("check"))
        check.assert_not_called()

    def test_rollback_needs_a_finished_update_kept(self):
        with (mock.patch.object(server, "VERSION", "abc1234"), mock.patch.object(server.update, "can_roll_back", return_value=False),
              mock.patch.object(server, "running_window", return_value=0), mock.patch.dict(server.STREAM, on=False),
              mock.patch.object(server.update, "rollback") as rollback, mock.patch.object(server.threading, "Timer") as timer):
            self.assertIn("no earlier version", server.update_now("rollback"))
        rollback.assert_not_called()
        timer.assert_not_called()

    def test_installer_question(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d, mock.patch.object(server, "ROOT", Path(d) / "couch-remote"):
            flag = Path(d) / "couch-remote" / "cache" / "installer-changed"
            flag.parent.mkdir(parents=True)
            flag.write_text("x")
            with mock.patch.object(server.subprocess, "Popen") as popen:
                server.installer_answer(True)
            self.assertTrue(popen.call_args.args[0][-1].endswith("install-couch.ps1"))
            self.assertTrue(flag.exists())  # the installer clears it once it has really finished
            server.installer_answer(False)
            self.assertFalse(flag.exists())

    def test_rollback_is_offered_after_an_update_by_an_older_updater(self):
        import json, tempfile
        with tempfile.TemporaryDirectory() as d:
            cache = Path(d) / "couch-remote" / "cache"
            (cache / "previous").mkdir(parents=True)
            (cache / "previous.json").write_text(json.dumps({"from": "a", "to": "b", "added": []}))  # no "done"
            self.assertTrue(server.update.can_roll_back(Path(d)))
            (cache / "previous.json").write_text(json.dumps({"from": "a", "to": "b", "added": [], "done": False}))
            self.assertFalse(server.update.can_roll_back(Path(d)))  # interrupted: recover() handles it


if __name__ == "__main__":
    unittest.main()
