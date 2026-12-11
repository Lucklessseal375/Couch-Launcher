"""Regression checks for Couch's background watchers and controller input."""
import ctypes
import queue
import sys
import threading
import unittest
from ctypes import wintypes
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server  # noqa: E402


class Hardening2Test(unittest.TestCase):
    def test_stalled_stream_drops_oldest_events_for_newest_page_only(self):
        older = queue.Queue()
        handler = server.Handler.__new__(server.Handler)

        def stall(_):
            newest = server.LISTENERS[-1]
            self.assertEqual(newest.maxsize, 200)
            for press in range(201):
                server.emit(str(press))
            self.assertEqual([newest.get_nowait() for _ in range(200)],
                             [str(press) for press in range(1, 201)])
            self.assertTrue(newest.empty())
            raise BrokenPipeError

        handler.send_response = stall
        with mock.patch.object(server, "LISTENERS", [older]):
            handler.stream_events()
            self.assertEqual(server.LISTENERS, [older])
        self.assertTrue(older.empty())

    def test_controller_selection_checks_and_updates_under_the_snapshot_lock(self):
        lock = threading.Lock()
        test = self

        class Pads(list):
            def __iter__(self):
                test.assertTrue(lock.locked())
                return super().__iter__()

        class Selection(list):
            def __setitem__(self, key, value):
                test.assertTrue(lock.locked())
                super().__setitem__(key, value)

        pad = {"id": 42}
        handler = server.Handler.__new__(server.Handler)
        handler.path = "/api/controllers"
        handler.gate = mock.Mock(return_value="local")
        handler.body = mock.Mock(return_value={"selected": 42})
        handler.send_json = mock.Mock()
        with (mock.patch.object(server, "PAD_LOCK", lock),
              mock.patch.object(server, "PADS", Pads([pad])),
              mock.patch.object(server, "PAD_SELECTED", Selection([None]))):
            handler.do_POST()
            handler.send_json.assert_called_once_with({"pads": [pad], "selected": 42, "active": 42})
            with lock:
                server.PADS.clear()
                server.PAD_SELECTED[0] = None
            handler.do_POST()
            handler.send_json.assert_called_with(mock.ANY, 409)
            self.assertIsNone(server.PAD_SELECTED[0])

    def test_stream_clears_only_after_twenty_seconds_of_service_downtime(self):
        stream = {"on": True, "device": "TV"}
        states = ["stopped", "stopped", "running", "stopped", "stopped", "stopped"]
        ticks = iter([0, 19, 30, 49, 50])
        with (mock.patch.object(server, "STREAM", stream),
              mock.patch.object(server, "STREAM_PHASE", ["playing"]),
              mock.patch.object(server, "sunshine_status", side_effect=states) as status,
              mock.patch.object(server, "stream_log", return_value=None),
              mock.patch.object(server.time, "monotonic", side_effect=lambda: next(ticks)),
              mock.patch.object(server.time, "sleep", side_effect=[None] * 6 + [StopIteration]),
              mock.patch.object(server, "keep_awake") as awake,
              mock.patch.object(server, "emit") as emit):
            with self.assertRaises(StopIteration):
                server.watch_sunshine()
        self.assertEqual(status.call_count, 6)
        self.assertEqual(stream, {"on": False, "device": ""})
        awake.assert_called_once()
        emit.assert_called_once_with("stream:off")

    def test_charging_probe_closes_file_when_event_creation_fails(self):
        class Iface(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD)]

        k, sa = mock.Mock(), mock.Mock()
        sa.SetupDiEnumDeviceInterfaces.return_value = True

        def detail(_devs, _interface, _buf, _size, required, _data):
            if required is not None:
                required._obj.value = 64

        sa.SetupDiGetDeviceInterfaceDetailW.side_effect = detail
        k.CreateFileW.return_value = 42
        k.CreateEventW.return_value = None
        with mock.patch.object(ctypes, "wstring_at", return_value="vid_054c&pid_0ce6"):
            self.assertIsNone(server._read_charging(k, sa, None, wintypes.DWORD(), Iface, mock.Mock()))
        self.assertIs(k.CreateEventW.restype, wintypes.HANDLE)
        k.ReadFile.assert_not_called()
        self.assertEqual([call.args[0].value for call in k.CloseHandle.call_args_list], [42])

    def test_idle_sleep_waits_while_a_program_plays_sound(self):
        sleeps = []
        calls = {"n": 0}

        def sleep(_s):
            calls["n"] += 1
            if calls["n"] > 2:
                raise StopIteration

        with (mock.patch.object(server.time, "sleep", sleep), mock.patch.object(server, "idle_seconds", return_value=99999),
              mock.patch.object(server, "load_choices", return_value={"sleep_idle": 1}),
              mock.patch.object(server, "running_window", return_value=0),
              mock.patch.object(server, "launcher_in_front", return_value=False),
              mock.patch.object(server.audio, "playing", return_value=True),
              mock.patch.object(server, "power", side_effect=sleeps.append)):
            with self.assertRaises(StopIteration):
                server.sleep_watch()
        self.assertEqual(sleeps, [])  # a video was playing: no sleep
        calls["n"] = 0
        with (mock.patch.object(server.time, "sleep", sleep), mock.patch.object(server, "idle_seconds", return_value=99999),
              mock.patch.object(server, "load_choices", return_value={"sleep_idle": 1}),
              mock.patch.object(server, "running_window", return_value=0),
              mock.patch.object(server, "launcher_in_front", return_value=False),
              mock.patch.object(server.audio, "playing", return_value=False),
              mock.patch.object(server, "power", side_effect=sleeps.append)):
            with self.assertRaises(StopIteration):
                server.sleep_watch()
        self.assertEqual(sleeps[0], "sleep")  # silence: it sleeps

    def test_idle_check_ignores_edge_only_while_the_launcher_is_in_front(self):
        for front, expected in ((True, ("msedge.exe",)), (False, ())):
            asked = []
            calls = {"n": 0}

            def sleep(_s):
                calls["n"] += 1
                if calls["n"] > 2:
                    raise StopIteration

            with (mock.patch.object(server.time, "sleep", sleep), mock.patch.object(server, "idle_seconds", return_value=99999),
                  mock.patch.object(server, "load_choices", return_value={"sleep_idle": 1}),
                  mock.patch.object(server, "running_window", return_value=0),
                  mock.patch.object(server, "launcher_in_front", return_value=front),
                  mock.patch.object(server.audio, "playing", side_effect=lambda ignore=(): asked.append(ignore) or True),
                  mock.patch.object(server, "power")):
                with self.assertRaises(StopIteration):
                    server.sleep_watch()
            self.assertEqual(asked[0], expected)
