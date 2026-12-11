import sys
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import server  # noqa: E402
server.log.disabled = True  # keep test runs out of the real server.log

COUCH, GAME, STEAM, DESK = 1, 2, 3, 4
EXE = {GAME: "game.exe", STEAM: "steam.exe", COUCH: "msedge.exe", DESK: "explorer.exe"}
CLASS = {DESK: "Progman"}


class StoreWindowLeftInFront(unittest.TestCase):
    """ReturnWatcher.check(): quit a game, Steam/Epic takes the screen, Couch has to come back by itself."""

    def watch(self, steps, game_seen=True):
        """steps: [(seconds since start, foreground window, game window still open)]. Returns the times Couch was restored."""
        clock, state, restored = [0.0], {}, []
        w = server.ReturnWatcher()
        w.arm()
        w.armed_at = 0.5  # armed at the start of the fake clock
        with mock.patch.object(server.time, "time", lambda: clock[0]), \
                mock.patch.object(server.user32, "GetForegroundWindow", lambda: state["fg"]), \
                mock.patch.object(server, "window_class", lambda h: CLASS.get(h, "Chrome_WidgetWin_1")), \
                mock.patch.object(server, "window_title", lambda h: server.LAUNCHER_TITLE if h == COUCH else "x"), \
                mock.patch.object(server, "window_exe", lambda h: EXE.get(h, "")), \
                mock.patch.object(server, "running_window", lambda: GAME if state["open"] else None), \
                mock.patch.dict(server.RUNNING, {"game_seen": game_seen}), \
                mock.patch.object(server, "open_launcher", lambda: restored.append(clock[0])):
            for t, fg, game_open in steps:
                clock[0], state["fg"], state["open"] = t, fg, game_open
                w.check()
        return restored

    def test_store_window_after_the_game_closes_brings_couch_back(self):
        self.assertEqual(self.watch([(1, GAME, True), (2, GAME, True), (3, STEAM, False), (4.5, STEAM, False), (6, STEAM, False)]), [3])  # the same check that sees the game gone

    def test_store_window_while_the_game_still_runs_is_left_alone(self):
        self.assertEqual(self.watch([(1, GAME, True), (2, STEAM, True), (30, STEAM, True)]), [])

    def test_app_tile_in_a_store_window_is_left_alone(self):  # Steam Big Picture is the app itself: game never seen
        self.assertEqual(self.watch([(1, STEAM, False), (3, STEAM, False)], game_seen=False), [])

    def test_store_window_opened_long_after_the_game_closed_is_left_alone(self):
        OTHER = 5  # you moved to some other program, and opened Steam a minute later yourself
        self.assertEqual(self.watch([(1, GAME, True), (3, OTHER, False), (60, STEAM, False)]), [])

    def test_desktop_after_the_game_still_restores(self):
        self.assertEqual(self.watch([(1, GAME, True), (3, DESK, False)]), [3])


class FailedLaunchThread(unittest.TestCase):
    def setUp(self):
        self.addCleanup(server.RUNNING.clear)
        server.RUNNING.clear()
        server.RUNNING.update(launch_id="L1", launch_phase="waiting", launch_error=None)

    def test_launcher_wont_start_is_reported(self):
        msgs, then = [], mock.Mock()
        with mock.patch.object(server.subprocess, "Popen", side_effect=OSError(740, "needs admin")):
            server.start_then([r"C:\Epic\EpicGamesLauncher.exe"], Path("nope.log"), "x", then, 5, on_fail=msgs.append)
        then.assert_not_called()
        self.assertEqual(len(msgs), 1)
        self.assertIn("EpicGamesLauncher.exe", msgs[0])

    def test_link_that_cannot_be_sent_is_reported(self):
        msgs = []
        with mock.patch.object(server.subprocess, "Popen"), mock.patch.object(server.time, "sleep"):
            server.start_then(["x.exe"], Path("nope.log"), "x", mock.Mock(side_effect=OSError("no handler")), 0, on_fail=msgs.append)
        self.assertEqual(len(msgs), 1)

    def test_without_on_fail_the_error_still_surfaces(self):
        with mock.patch.object(server.subprocess, "Popen", side_effect=OSError("x")), self.assertRaises(OSError):
            server.start_then(["x.exe"], Path("nope.log"), "x", lambda: None, 5)

    def test_fail_launch_marks_this_launch_and_puts_settings_back(self):
        undo = mock.Mock()
        server.RUNNING["undo"] = undo
        server.fail_launch("L1", "Couldn't start it")
        self.assertEqual((server.RUNNING["launch_phase"], server.RUNNING["launch_error"]), ("failed", "Couldn't start it"))
        undo.assert_called_once()
        self.assertNotIn("undo", server.RUNNING)

    def test_a_newer_launch_is_not_failed_by_an_older_thread(self):
        server.fail_launch("L0", "old")
        server.fail_launch(None, "none")
        self.assertEqual((server.RUNNING["launch_phase"], server.RUNNING["launch_error"]), ("waiting", None))

    def test_failure_before_the_handler_finishes_is_not_lost(self):
        server.RUNNING.clear()  # /api/launch holds the lock while it works, and sets RUNNING last
        done = threading.Event()
        with server.LAUNCH_LOCK:
            t = threading.Thread(target=lambda: (server.fail_launch("L2", "quick"), done.set()))
            t.start()
            self.assertFalse(done.wait(0.2))  # waits for the handler
            server.RUNNING.update(launch_id="L2", launch_phase="waiting", launch_error=None)
        t.join(2)
        self.assertEqual(server.RUNNING["launch_phase"], "failed")


class PlumbingToTheThreads(unittest.TestCase):
    def test_both_store_threads_get_on_fail(self):
        gta = {"id": "gta5", "name": "GTA", "kind": "url", "target": "com.epicgames.launcher://x", "rockstar": True}
        fail, threads = (lambda why: None), []
        registry = mock.MagicMock()
        registry.OpenKey.return_value.__enter__.return_value = "key"
        registry.QueryValueEx.return_value = (r'"C:\Epic\EpicGamesLauncher.exe" "%1"', 1)
        thread = lambda **k: threads.append(k) or mock.Mock()
        with mock.patch.object(server, "load_games", return_value=[gta]), mock.patch.object(server, "load_apps", return_value=([], [])), \
                mock.patch.object(server, "load_choices", return_value={"played": {}}), mock.patch.object(server, "save_choices"), \
                mock.patch.object(server, "exe_running", return_value=False), mock.patch.object(server, "winreg", registry), \
                mock.patch.object(server.threading, "Thread", side_effect=thread):
            server.launch_app("gta5", on_fail=fail)  # Rockstar closed: its worker starts first
            rockstar = threads.pop()
            self.assertIs(rockstar["kwargs"]["on_fail"], fail)
            rockstar["args"][3]()  # Rockstar is signed in: the link goes, and Epic is closed too
            epic = threads.pop()
        self.assertEqual(epic["args"][0][0], r"C:\Epic\EpicGamesLauncher.exe")
        self.assertIs(epic["kwargs"]["on_fail"], fail)


if __name__ == "__main__":
    unittest.main()
