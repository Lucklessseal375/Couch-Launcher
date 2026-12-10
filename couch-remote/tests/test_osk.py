import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import osk  # noqa: E402
import server  # noqa: E402
server.log.disabled = True  # keep test runs out of the real server.log


class Keys(unittest.TestCase):
    def test_starts_on_q_and_types_it(self):
        self.assertEqual(osk.handle(osk.new_state(), "a"), ("q", None, False))

    def test_shift_gives_one_capital(self):
        s = osk.new_state()
        osk.handle(s, "l1")
        self.assertEqual([osk.handle(s, "a")[0], osk.handle(s, "a")[0]], ["Q", "q"])

    def test_l1_twice_is_caps_lock_and_a_third_time_ends_it(self):
        s = osk.new_state()
        osk.handle(s, "l1")
        osk.handle(s, "l1")
        self.assertEqual([osk.handle(s, "a")[0], osk.handle(s, "a")[0]], ["Q", "Q"])
        osk.handle(s, "l1")
        self.assertEqual(osk.handle(s, "a")[0], "q")

    def test_dot_com_key(self):
        s = osk.new_state() | {"row": 3, "col": 9}
        self.assertEqual(osk.handle(s, "a")[0], ".com")

    def test_right_stick_moves_the_cursor_and_r3_moves_the_keyboard(self):
        s = osk.new_state()
        self.assertEqual(osk.handle(s, "cursor_left"), (None, "left", False))
        self.assertEqual(osk.handle(s, "cursor_right"), (None, "right", False))
        osk.handle(s, "r3")
        self.assertTrue(s["top"])
        self.assertEqual((s["row"], s["col"]), (1, 0))  # neither moves the selection

    def test_controller_shortcuts(self):
        for button, said in {"x": (None, "backspace", False), "y": (" ", None, False), "r1": (None, "tab", False),
                             "r2": (None, "enter", True), "b": (None, None, True),
                             "options": (None, None, True), "keyboard": (None, None, True)}.items():
            self.assertEqual(osk.handle(osk.new_state(), button), said, button)

    def test_every_key_can_be_reached(self):
        s, seen = osk.new_state(), set()
        for _ in osk.rows(s):
            for _ in osk.rows(s)[s["row"]]:
                seen.add((s["row"], s["col"]))
                osk.handle(s, "right")
            osk.handle(s, "down")
        self.assertEqual(len(seen), sum(map(len, osk.rows(s))))

    def test_both_pages_have_the_same_shape(self):  # so L2 never leaves the focus on a missing key
        s = osk.new_state()
        before = [len(r) for r in osk.rows(s)]
        osk.handle(s, "l2")
        self.assertEqual([len(r) for r in osk.rows(s)], before)


class Position(unittest.TestCase):
    SCREENS = {"1080p": (0, 0, 1920, 1080), "4K": (0, 0, 3840, 2160), "TV to the left": (-1920, 0, 0, 1080),
               "TV below": (320, 1440, 1600, 2160), "ultrawide": (0, 0, 3440, 1440), "portrait": (0, 0, 1080, 1920)}

    def test_always_wholly_on_the_apps_screen_and_centred(self):
        for name, (left, top, right, bottom) in self.SCREENS.items():
            for at_top in (False, True):
                x, y, w, h = osk.place((left, top, right, bottom), at_top)
                with self.subTest(name, at_top=at_top):
                    self.assertTrue(left <= x and x + w <= right and top <= y and y + h <= bottom)
                    self.assertAlmostEqual(x - left, right - (x + w), delta=1)
                    self.assertLess(h, (bottom - top) * .43)  # leaves room for the app
                    middle = y + h / 2
                    self.assertEqual(middle < (top + bottom) / 2, at_top)


class OverApps(unittest.TestCase):
    def setUp(self):
        self.proc = mock.Mock()
        self.proc.poll.return_value = None
        self.pid = 100
        for target, name, kw in ((server, "window_pid", {"side_effect": lambda h: self.pid}),
                                 (server.subprocess, "Popen", {"return_value": self.proc}),
                                 (server, "launcher_in_front", {"return_value": False}),
                                 (server, "type_text", {}), (server, "press", {})):
            patcher = mock.patch.object(target, name, **kw)
            setattr(self, name, patcher.start())
            self.addCleanup(patcher.stop)
        server.OSK[0] = None
        self.addCleanup(server.OSK.__setitem__, 0, None)

    def test_ps_triangle_opens_it_then_it_types_then_closes(self):
        self.assertTrue(server.app_keyboard("keyboard"))
        self.assertTrue(server.app_keyboard("a"))
        self.type_text.assert_called_once_with("q")
        self.assertTrue(server.app_keyboard("keyboard"))
        self.proc.stdin.close.assert_called_once()
        self.assertFalse(server.app_keyboard("a"))

    def test_the_window_is_told_when_cross_and_circle_are_swapped(self):
        with mock.patch.object(server, "SWAP", [True]):
            server.app_keyboard("keyboard")
        self.assertIn('"swap": true', self.proc.stdin.write.call_args.args[0])

    def test_a_window_that_cannot_start_leaves_the_controller_working(self):
        self.Popen.side_effect = OSError("no")
        self.assertTrue(server.app_keyboard("keyboard"))
        self.assertIsNone(server.OSK[0])

    def test_enter_sends_and_closes(self):
        server.app_keyboard("keyboard")
        self.assertTrue(server.app_keyboard("r2"))
        self.press.assert_called_once_with("enter")
        self.assertIsNone(server.OSK[0])

    def test_no_ordinary_button_opens_it(self):
        for button in ("options", "a", "b", "x", "y", "l1", "r2", "up"):
            self.assertFalse(server.app_keyboard(button), button)
        self.Popen.assert_not_called()

    def test_couch_keeps_its_own_keyboard(self):
        self.launcher_in_front.return_value = True
        self.assertFalse(server.app_keyboard("keyboard"))
        self.Popen.assert_not_called()

    def test_another_window_even_of_the_same_program_gets_nothing(self):
        server.app_keyboard("keyboard")
        self.pid = 200
        self.assertFalse(server.app_keyboard("a"))
        self.type_text.assert_not_called()
        self.assertIsNone(server.OSK[0])

    def test_ps_button_home_closes_it(self):
        server.app_keyboard("keyboard")
        self.assertFalse(server.app_keyboard("home"))
        self.assertIsNone(server.OSK[0])

    def test_a_window_that_died_gives_the_buttons_back(self):
        server.app_keyboard("keyboard")
        self.proc.poll.return_value = 1
        self.assertFalse(server.app_keyboard("a"))
        self.type_text.assert_not_called()


if __name__ == "__main__":
    unittest.main()
