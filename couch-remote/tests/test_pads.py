import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import lowbattery  # noqa: E402
import server  # noqa: E402
server.log.disabled = True  # keep test runs out of the real server.log


class PadLevels(unittest.TestCase):
    def test_sdl_levels_map_to_pygame_names(self):
        self.assertEqual([server.sdl_power_level(n) for n in (-1, 0, 1, 2, 3, 4, 5, 9)],
                         ["unknown", "empty", "low", "medium", "full", "wired", "max", "unknown"])

    def test_virtual_pad_without_battery_doesnt_alarm(self):
        # Sunshine's virtual Xbox pad reports wired/unknown: never "empty" or "low"
        self.assertEqual(server.pad_status_for([server.sdl_power_level(-1)]), "pad:max")

    def test_charging_pad_is_marked(self):
        self.assertEqual(server.pad_status_for(["empty", "wired"], charging=(0,)), "pad:empty+,wired")


class LowBatteryNote(unittest.TestCase):
    def test_only_when_another_pad_runs_low(self):
        self.assertTrue(server.newly_low("pad:medium", "pad:low"))
        self.assertTrue(server.newly_low("pad:low,medium", "pad:low,low"))
        self.assertFalse(server.newly_low("pad:low", "pad:empty"))
        self.assertFalse(server.newly_low("pad:medium", "pad:low+"))  # on charge
        self.assertFalse(server.newly_low("pad:low+", "pad:low"))  # the charge reading dropped out
        self.assertTrue(server.newly_low("pad:low+,medium", "pad:low+,low"))  # a second one, the first charging
        self.assertFalse(server.newly_low("pad:low,medium+", "pad:low,low+"))  # the new low one is on charge
        self.assertTrue(server.newly_low("pad:low+,medium", "pad:low,low"))  # a second one while the first's reading dropped out

    def test_shows_once_over_a_game_but_not_over_couch(self):
        with mock.patch.object(server, "LOW_WARNED", [0.0]), mock.patch.object(server.subprocess, "Popen") as popen:
            with mock.patch.object(server, "launcher_in_front", return_value=True):
                server.warn_low_battery()
            popen.assert_not_called()
            with mock.patch.object(server, "launcher_in_front", return_value=False):
                server.warn_low_battery()
                server.warn_low_battery()  # a level that flickers mustn't keep popping up
            popen.assert_called_once()

    def test_stays_small_and_in_the_corner(self):
        x, y, w, h = lowbattery.place((0, 0, 1920, 1080))
        self.assertLess(w * h, 1920 * 1080 * .02)
        self.assertGreater(x, 1920 * .75)
        self.assertLess(y + h, 1080 * .15)


class LauncherController(unittest.TestCase):
    def test_switch_and_fall_back_after_disconnect(self):
        pads = [{"id": 0}, {"id": 7}]
        with mock.patch.multiple(server, PADS=pads, PAD_SELECTED=[7], PAD_LAST_USED=[0]):
            self.assertEqual(server.controller_input()["active"], 7)
            self.assertFalse(server.allows_launcher_pad(0, 7))
            pads.pop()
            state = server.controller_input()
            self.assertIsNone(state["selected"])
            self.assertEqual(state["active"], 0)
            self.assertTrue(server.allows_launcher_pad(0, state["selected"]))

    def test_virtual_pad_is_recognized_by_driver_name_or_path(self):
        self.assertTrue(server.virtual_controller("DualSense", "ROOT/VIBESHINEVIRTUALGAMEPAD"))
        self.assertTrue(server.virtual_controller("Virtual Gamepad", ""))
        self.assertFalse(server.virtual_controller("DualSense Wireless Controller", ""))


if __name__ == "__main__":
    unittest.main()
