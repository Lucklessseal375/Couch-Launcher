"""Regression checks for launcher hardening without real controllers or windows."""
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server  # noqa: E402


class HardeningTest(unittest.TestCase):
    def test_choices_recover_backup_but_propagate_read_errors(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "choices.json"
            with (mock.patch.object(server, "CHOICES_FILE", path),
                  mock.patch.object(server.os, "fsync", wraps=server.os.fsync) as sync):
                path.write_text('{"pinned": ["steam:1"], "played": [], "hidden": 5}', encoding="utf-8")
                server.save_choices({"pinned": ["steam:2"]})
                sync.assert_called_once()
                path.write_bytes(b"\0" * 16)
                choices = server.load_choices()
                self.assertEqual(choices["pinned"], ["steam:1"])
                self.assertEqual((choices["played"], choices["hidden"]), ({}, []))
                with mock.patch.object(Path, "read_text", side_effect=PermissionError):
                    with self.assertRaises(PermissionError):
                        server.load_choices()

    def test_request_body_rejects_invalid_lengths_and_non_objects(self):
        handler = server.Handler.__new__(server.Handler)
        handler.rfile = mock.Mock()
        for length in ("-1", "oops", "10001"):
            handler.headers = {"Content-Length": length}
            self.assertEqual(handler.body(), {})
        handler.rfile.read.assert_not_called()
        handler.path = "/api/padaudio"
        handler.headers = {"Content-Length": "oops"}
        handler.gate = mock.Mock(return_value="local")
        handler.send_json = mock.Mock()
        handler.do_POST()
        handler.send_json.assert_called_once_with({"error": "bad audio"}, 400)
        handler.rfile.read.assert_not_called()
        handler.headers = {"Content-Length": "2"}
        handler.rfile.read.return_value = b"[]"
        self.assertEqual(handler.body(), {})

    def test_public_https_rejects_any_non_public_address(self):
        def addr(ip):
            return (0, 0, 0, "", (ip, 443))

        with mock.patch.object(server.socket, "getaddrinfo", return_value=[addr("8.8.8.8")]) as resolve:
            self.assertTrue(server.public_https("https://example.com"))
            self.assertFalse(server.public_https("http://example.com"))
            self.assertFalse(server.public_https("file:///example.png"))
            for ip in ("127.0.0.1", "192.168.1.2", "169.254.1.2", "240.0.0.1", "224.0.0.1", "::1"):
                with self.subTest(ip=ip):
                    resolve.return_value = [addr("8.8.8.8"), addr(ip)]
                    self.assertFalse(server.public_https("https://example.com"))

    def test_watchers_stop_when_the_same_game_is_relaunched(self):
        running = dict(name="game", is_game=True, fullscreen=False, exe="", windows=[], launch_id=1)
        undo = running["undo"] = mock.Mock()

        def relaunch(_):
            running["launch_id"] = 2

        with (mock.patch.object(server, "RUNNING", running),
              mock.patch.object(server.time, "sleep", side_effect=relaunch),
              mock.patch.object(server, "visible_windows") as windows,
              mock.patch.object(server, "running_window") as window):
            server.focus_what_opens([], 1)
            running["launch_id"] = 1
            server.game_mode_watch(server.time.time(), launch_id=1)
        windows.assert_not_called()
        window.assert_not_called()
        undo.assert_not_called()

    def test_home_does_not_start_a_second_focus_while_busy(self):
        release = threading.Event()
        with mock.patch.object(server, "focus_window", side_effect=lambda _: release.wait(5)) as focus:
            pending = server.controller_home(None, lambda: server.focus_window(42))
            try:
                self.assertTrue(pending.daemon)
                self.assertIs(server.controller_home(pending, lambda: server.focus_window(7)), pending)
            finally:
                release.set()
                pending.join(5)
            focus.assert_called_once_with(42)

    def test_load_choices_keeps_every_key_startup_reads(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(server, "CHOICES_FILE", Path(d) / "choices.json"):
            self.assertEqual(server.load_choices()["stream_device"], "")
            (Path(d) / "choices.json").write_text('{"stream_device": "Apple TV"}', encoding="utf-8")
            self.assertEqual(server.load_choices()["stream_device"], "Apple TV")

    def test_second_low_controller_warns_during_cooldown(self):
        with (mock.patch.object(server, "LOW_WARNED", [0.0]),
              mock.patch.object(server, "LOW_WARNED_COUNT", [0]),
              mock.patch.object(server, "launcher_in_front", return_value=False),
              mock.patch.object(server.subprocess, "Popen") as popen):
            server.warn_low_battery(1)
            server.warn_low_battery(1)
            server.warn_low_battery(2)
            server.warn_low_battery(2)
            self.assertEqual(popen.call_count, 2)

    def test_launch_fetch_has_a_deadline_and_releases_the_guard(self):
        html = (server.WEB / "launcher.html").read_text(encoding="utf-8")
        launch = html.split("async function launch(body, name, rgb) {", 1)[1].split("\n}", 1)[0]
        self.assertIn("new AbortController()", launch)
        self.assertIn("ctrl.abort(), 20000", launch)
        self.assertIn('api("/api/launch", body, ctrl.signal)', launch)
        self.assertIn("finally { clearTimeout(deadline); }", launch)


if __name__ == "__main__":
    unittest.main()
