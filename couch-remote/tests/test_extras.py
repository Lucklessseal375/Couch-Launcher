import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import server  # noqa: E402
server.log.disabled = True  # keep test runs out of the real server.log


class SleepRules(unittest.TestCase):
    def setUp(self):
        server.SLEEP["at"] = 0
        self.addCleanup(server.SLEEP.update, at=0)

    def test_timer_sleeps_when_it_runs_out_even_mid_game(self):
        server.SLEEP["at"] = 1000
        self.assertFalse(server.sleep_due(999, 0, 0, False, True))
        self.assertTrue(server.sleep_due(1000, 0, 0, True, True))

    def test_idle_rule_waits_for_nothing_playing(self):
        self.assertTrue(server.sleep_due(0, 3600, 60, False, False))
        self.assertFalse(server.sleep_due(0, 3599, 60, False, False))
        self.assertFalse(server.sleep_due(0, 7200, 60, True, False))  # streaming to the Apple TV
        self.assertFalse(server.sleep_due(0, 7200, 60, False, True))  # a game is open
        self.assertFalse(server.sleep_due(0, 7200, 0, False, False))  # rule off


class Wlan(unittest.TestCase):
    def test_wifi_with_signal(self):
        out = "    Name                   : Wi-Fi\n    State                  : connected\n    SSID                   : Home\n" \
              "    BSSID                  : aa:bb\n    Signal                 : 80%\n"
        self.assertEqual(server.parse_wlan(out), {"kind": "wifi", "signal": 80, "name": "Home"})

    def test_no_wifi_is_wired(self):
        self.assertEqual(server.parse_wlan("There is no wireless interface on the system."), {"kind": "wired"})
        self.assertEqual(server.parse_wlan("    State : disconnected\n"), {"kind": "wired"})


class GameChoices(unittest.TestCase):
    def setUp(self):
        d = tempfile.mkdtemp()
        patches = [mock.patch.object(server, "CHOICES_FILE", Path(d) / "choices.json"),
                   mock.patch.object(server, "load_games", lambda: [{"id": "gta5", "name": "GTA V Enhanced", "lastPlayed": 0}]),
                   mock.patch.object(server, "steam_games", lambda: [{"appid": 2, "name": "Cuphead", "lastPlayed": 5}]),
                   mock.patch.object(server, "steam_playtime", lambda: {})]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def test_rename_and_art_show_and_reset(self):
        server.set_choice("rename", "gta5", "GTA")
        server.set_choice("art", "gta5", "/media/Screenshot (3).png")
        g = next(g for g in server.library()[0] if g["key"] == "gta5")
        self.assertEqual((g["title"], g["name"], g["hero"]), ("GTA", "GTA V Enhanced", "/media/Screenshot (3).png"))
        server.set_choice("rename", "gta5", "")
        server.set_choice("art", "gta5", "")
        g = next(g for g in server.library()[0] if g["key"] == "gta5")
        self.assertNotIn("title", g)
        self.assertNotIn("hero", g)

    def test_art_must_be_a_screenshot(self):
        with self.assertRaises(ValueError):
            server.set_choice("art", "gta5", "https://example.com/x.png")

    def test_unhide_one(self):
        server.set_choice("hide", "gta5")
        server.set_choice("hide", "steam:2")
        self.assertEqual([h["key"] for h in server.library()[1]], ["steam:2", "gta5"])
        server.set_choice("unhide", "gta5")
        self.assertEqual(server.library()[1], [{"name": "Cuphead", "key": "steam:2"}])
        self.assertEqual(json.loads(server.CHOICES_FILE.read_text(encoding="utf-8"))["hidden"], ["steam:2"])


class KeepAwake(unittest.TestCase):
    def test_request_made_and_released(self):
        k = mock.Mock()
        k.PowerCreateRequest.return_value = 42
        with mock.patch.object(server.ctypes.windll, "kernel32", k):
            server.keep_awake(True, "Streaming to Apple TV")
            server.keep_awake(True, "again")  # already held: no second request
            self.assertEqual(k.PowerCreateRequest.call_count, 1)
            self.assertEqual(k.PowerSetRequest.call_count, 2)  # display and system
            server.keep_awake(False)
            self.assertEqual(k.PowerClearRequest.call_count, 2)
            k.CloseHandle.assert_called_once()
        self.assertIsNone(server.AWAKE[0])


class SteamBigPicture(unittest.TestCase):
    def open_bp(self, steam_running, error=None):
        with mock.patch.object(server, "exe_running", return_value=steam_running), \
                mock.patch.object(server.winreg, "OpenKey", mock.MagicMock()), \
                mock.patch.object(server.winreg, "QueryValueEx", return_value=(r'"C:\Steam\steam.exe" -- "%1"', 1)), \
                mock.patch.object(server.subprocess, "Popen", side_effect=error) as popen:
            server.open_url("steam://open/bigpicture")
        return popen.call_args[0][0]

    def test_closed_steam_starts_straight_in_big_picture(self):
        self.assertEqual(self.open_bp(False), [r"C:\Steam\steam.exe", "-gamepadui"])

    def test_closed_steam_that_wants_admin_goes_through_windows(self):  # WinError 740
        with mock.patch.object(server.os, "startfile") as startfile:
            self.open_bp(False, OSError("elevation"))
        startfile.assert_called_once_with(r"C:\Steam\steam.exe", "open", "-gamepadui", r"C:\Steam")

    def test_running_steam_gets_the_link(self):
        self.assertEqual(self.open_bp(True), [r"C:\Steam\steam.exe", "--", "steam://open/bigpicture"])


class RemoteKeys(unittest.TestCase):
    def run_key(self, key, in_couch, exe="msedge.exe"):
        with mock.patch.object(server, "launcher_in_front", return_value=in_couch), \
                mock.patch.object(server, "window_exe", return_value=exe), \
                mock.patch.object(server, "emit") as emit, mock.patch.object(server, "press") as press, \
                mock.patch.object(server, "back_or_close") as boc:
            server.remote_key(key)
            time.sleep(0.05)  # back_or_close runs on a thread
        return emit, press, boc

    def test_back_in_couch_is_the_controller_circle(self):
        emit, press, _ = self.run_key("escape", True)
        emit.assert_called_once_with("b")
        press.assert_not_called()

    def test_back_in_stremio_goes_back_like_the_controller(self):
        _, press, boc = self.run_key("escape", False, "stremio-shell-ng.exe")
        self.assertEqual(boc.call_args[0][1], "backspace")
        press.assert_not_called()

    def test_other_keys_and_other_apps_get_the_real_key(self):
        _, press, _ = self.run_key("escape", False)
        press.assert_called_once_with("escape")
        _, press, _ = self.run_key("volup", True)
        press.assert_called_once_with("volup")


class Diagnostics(unittest.TestCase):
    def test_user_folder_and_name_are_taken_out(self):
        with mock.patch.object(server.Path, "home", return_value=Path(r"C:\Users\pat")), \
                mock.patch.dict(server.os.environ, {"USERNAME": "pat"}):
            self.assertEqual(server.redact(r"C:\Users\pat\x.log pat's PC, patio"), r"%USERPROFILE%\x.log <user>'s PC, patio")

    def test_lines_cover_version_streaming_and_problems(self):
        with mock.patch.object(server, "library", return_value=([], [])), \
                mock.patch.object(server, "shown_apps", return_value=([{"id": "a"}], [])), \
                mock.patch.object(server, "sunshine_status", return_value="running"):
            text = "\n".join(server.diagnostics())
        for part in ("Couch ", "Last update check:", "Streaming: Vibepollo running", "Apps: 1, games: 0", "Recent problems:"):
            self.assertIn(part, text)


class DisplayModes(unittest.TestCase):
    def test_menu_offers_main_sizes_and_faster_refresh(self):
        import display
        all_modes = [(3840, 2160, 120), (3840, 2160, 60), (3840, 2160, 30), (2560, 1440, 144), (1920, 1080, 60),
                     (1920, 1080, 120), (1600, 900, 60)]
        self.assertEqual(display.choices(all_modes, (3840, 2160, 60)),
                         [(3840, 2160, 60), (3840, 2160, 120), (2560, 1440, 144), (1920, 1080, 120)])

    def test_only_modes_the_tv_offers(self):
        with mock.patch.object(server.display, "modes", return_value=[(1920, 1080, 60)]):
            self.assertEqual(server.valid_mode(["1920", 1080, 60]), (1920, 1080, 60))
            with self.assertRaises(ValueError):
                server.valid_mode([7680, 4320, 60])

    def test_tried_mode_undoes_itself(self):
        with mock.patch.object(server.display, "modes", return_value=[(1920, 1080, 60)]), \
                mock.patch.object(server.display, "apply", return_value=True), \
                mock.patch.object(server.display, "restore") as restore, \
                mock.patch.object(server.threading, "Timer") as timer:
            server.try_mode([1920, 1080, 60])
            self.assertEqual(timer.call_args[0], (15, server.undo_mode))
            server.undo_mode()
        restore.assert_called_once()

    def test_kept_mode_is_saved_per_game_and_cleared(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d, mock.patch.object(server, "CHOICES_FILE", Path(d) / "c.json"), \
                mock.patch.object(server.display, "modes", return_value=[(1920, 1080, 60)]), \
                mock.patch.object(server.display, "restore"):
            server.set_game_mode("steam:1", [1920, 1080, 60])
            self.assertEqual(server.load_choices()["display"], {"steam:1": {"tv": [1920, 1080, 60]}})
            server.set_game_mode("steam:1")
            self.assertEqual(server.load_choices()["display"], {})

    def test_desktop_mode_returns_when_the_game_closes(self):
        clock = [0.0]
        windows = iter([None, 7, 7, None])  # starting, playing, playing, closed
        with mock.patch.object(server.time, "time", lambda: clock[0]),                 mock.patch.object(server.time, "sleep", lambda s: clock.__setitem__(0, clock[0] + s)),                 mock.patch.object(server, "running_window", lambda: next(windows)),                 mock.patch.object(server.display, "restore") as restore:
            server.game_mode_watch(0.0)
        restore.assert_called_once()
        self.assertEqual(clock[0], 8)  # right after the window went, not at the 2-minute fallback

    def test_game_that_never_opens_gets_the_desktop_back_after_2_minutes(self):
        clock = [0.0]
        with mock.patch.object(server.time, "time", lambda: clock[0]),                 mock.patch.object(server.time, "sleep", lambda s: clock.__setitem__(0, clock[0] + s)),                 mock.patch.object(server, "running_window", lambda: None),                 mock.patch.object(server.display, "restore") as restore:
            server.game_mode_watch(0.0)
        restore.assert_called_once()
        self.assertTrue(120 < clock[0] <= 124)


class BluetoothPairing(unittest.TestCase):
    def test_only_devices_from_the_last_scan_can_be_paired(self):
        server.BT_SEEN[:] = ["dev-1"]
        with mock.patch.object(server.bluetooth, "pair", return_value="paired") as pair:
            self.assertEqual(server.bt_pair("dev-1"), "paired")
            with self.assertRaises(ValueError):
                server.bt_pair("Bluetooth#someone-elses-device")
        pair.assert_called_once_with("dev-1")

    def test_missing_packages_are_reported_not_crashed(self):
        import bluetooth
        with mock.patch.object(bluetooth, "DeviceInformation", None):
            self.assertFalse(bluetooth.available())


class GameAudio(unittest.TestCase):
    DEVS = [{"id": "tv", "name": "SAMSUNG", "default": True}, {"id": "hp", "name": "AirPods Pro", "default": False}]

    def setUp(self):
        import tempfile
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        for p in (mock.patch.object(server, "CHOICES_FILE", Path(d.name) / "c.json"),
                  mock.patch.object(server.audio, "outputs", return_value=self.DEVS)):
            p.start()
            self.addCleanup(p.stop)

    def test_saved_per_game_and_cleared(self):
        server.set_game_audio("steam:1", "hp")
        self.assertEqual(server.load_choices()["game_audio"], {"steam:1": {"id": "hp", "name": "AirPods Pro"}})
        server.set_game_audio("steam:1", "")
        self.assertEqual(server.load_choices()["game_audio"], {})
        with self.assertRaises(ValueError):
            server.set_game_audio("steam:1", "unplugged")

    def test_switches_at_launch_and_back_to_the_usual_output(self):
        server.set_game_audio("steam:1", "hp")
        with server.CHOICES_LOCK:
            c = server.load_choices(); c["audio"] = {"id": "tv", "name": "SAMSUNG"}; server.save_choices(c)
        started = []
        with mock.patch.object(server.audio, "set_default") as set_default, \
                mock.patch.object(server.audio, "default_ids", return_value=("tv", "tv", "tv")), \
                mock.patch.object(server.threading, "Thread", lambda target, args, daemon: started.append(args) or mock.MagicMock()):
            server.start_game_audio("steam:1")
            self.assertEqual(server.GAME_AUDIO[0]["id"], "hp")  # keep_audio now holds the game's output
            set_default.assert_called_with("hp")
            started[0][1]()  # the game closed
        self.assertIsNone(server.GAME_AUDIO[0])
        set_default.assert_called_with("tv")

    def test_back_to_what_it_was_when_no_usual_output_is_chosen(self):
        server.set_game_audio("steam:1", "hp")
        started = []
        with mock.patch.object(server.audio, "set_default") as set_default, \
                mock.patch.object(server.audio, "default_ids", return_value=("tv", "tv", "tv")), \
                mock.patch.object(server.threading, "Thread", lambda target, args, daemon: started.append(args) or mock.MagicMock()):
            server.start_game_audio("steam:1")
            started[0][1]()
        set_default.assert_called_with("tv")

    def test_unplugged_output_leaves_sound_alone(self):
        with server.CHOICES_LOCK:
            c = server.load_choices(); c["game_audio"]["steam:2"] = {"id": "gone", "name": "Old headset"}; server.save_choices(c)
        with mock.patch.object(server.audio, "set_default") as set_default:
            server.start_game_audio("steam:2")
        set_default.assert_not_called()


class MusicAndMixer(unittest.TestCase):
    def test_music_folder_songs_only_audio_files(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            m = Path(d) / "Music"; (m / "Album").mkdir(parents=True)
            for f in ("b.mp3", "notes.txt", "Album/a.flac", "cover.jpg"):
                (m / f).write_bytes(b"x")
            with mock.patch.dict(server.os.environ, {"USERPROFILE": d}):
                self.assertEqual([p.name for p in server.music_files()], ["a.flac", "b.mp3"])

    def test_mixer_keeps_youtube_apart_from_couchs_sounds(self):
        sessions = [{"exe": "steam.exe", "pid": 1, "level": 80, "muted": False},
                    {"exe": "msedge.exe", "pid": 2, "level": 90, "muted": False},
                    {"exe": "msedge.exe", "pid": 3, "level": 60, "muted": False}]
        with mock.patch.object(server.audio, "app_sessions", return_value=sessions),                 mock.patch.object(server, "edge_profiles", return_value={2: "launcher", 3: "web-youtube"}),                 mock.patch.object(server, "running_window", return_value=None),                 mock.patch.object(server.audio, "set_session_volume") as setv:
            self.assertEqual([(a["name"], a["level"]) for a in server.mixer()],
                             [("Couch's sounds and music", 90), ("Steam", 80), ("YouTube", 60)])
            server.set_mixer("msedge.exe:web-youtube", 40)
            setv.assert_called_once_with({3}, 40)  # YouTube only, Couch's sounds untouched
            with self.assertRaises(ValueError):
                server.set_mixer("notplaying.exe", 40)


class YouTubeRemote(unittest.TestCase):
    def test_triangle_searches_and_the_triggers_seek(self):  # keys read from YouTube TV's own code
        self.assertEqual([server.KEYS[server.TV_KEYS[b]][0] for b in ("y", "l2", "r2")], [ord("S"), ord("J"), ord("L")])

    def test_every_tv_button_has_a_key_to_press(self):
        self.assertLessEqual(set(server.TV_KEYS.values()), set(server.KEYS))

    def test_the_tv_window_ignores_windows_scaling(self):  # at 300% YouTube sees a 720p screen and stops at 720p
        with mock.patch.object(server, "edge_kiosk", side_effect=RuntimeError("stop here")) as kiosk, \
                mock.patch.object(server, "end_profile_edge"), mock.patch.object(server, "pid_window", return_value=0), \
                mock.patch.object(server, "PROFILES", Path(tempfile.mkdtemp())):
            with self.assertRaises(RuntimeError):
                server.edge_tv("https://www.youtube.com/tv", "web-test")
        self.assertIn("--force-device-scale-factor=1", kiosk.call_args.kwargs["extra"])

    def test_youtube_is_told_it_is_a_ps4(self):  # measured on one 4K video: Samsung and Cobalt stopped at 720p or less
        self.assertIn("PS4; Leanback Shell", server.TV_USER_AGENT)
        self.assertNotEqual(server.TV_HINTS["platform"], "Windows")  # or youtube.com/tv turns into the desktop site


if __name__ == "__main__":
    unittest.main()
