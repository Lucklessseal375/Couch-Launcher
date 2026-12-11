import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import server


TV = [1920, 1080, 60]
STREAM = [1280, 720, 60]
GAME = "steam:1"


class DisplayProfiles(unittest.TestCase):
    def setUp(self):
        self.choices = Path(self.enterContext(tempfile.TemporaryDirectory())) / "choices.json"
        self.enterContext(mock.patch.object(server, "CHOICES_FILE", self.choices))

    def write_display(self, saved):
        self.choices.write_text(json.dumps({"display": saved}), encoding="utf-8")

    def test_legacy_mode_is_read_as_tv(self):
        self.write_display({GAME: TV})
        self.assertEqual(server.load_choices()["display"], {GAME: {"tv": TV}})

    def test_launch_uses_the_active_place(self):
        self.write_display({GAME: {"tv": TV, "stream": STREAM}, "steam:2": TV})
        with mock.patch.dict(server.STREAM, on=False):
            self.assertEqual(server.game_mode(GAME), TV)
        with mock.patch.dict(server.STREAM, on=True):
            self.assertEqual(server.game_mode(GAME), STREAM)
            self.assertIsNone(server.game_mode("steam:2"))

    def test_clearing_the_active_place_keeps_the_other(self):
        self.write_display({GAME: {"tv": TV, "stream": STREAM}})
        with mock.patch.dict(server.STREAM, on=True):
            server.set_game_mode(GAME)
        self.assertEqual(server.load_choices()["display"], {GAME: {"tv": TV}})

    def test_bad_values_are_dropped(self):
        self.write_display({
            GAME: {"tv": TV, "stream": [1280, 720, False], "other": STREAM},
            "steam:2": [1920, 1080],
            "steam:3": {"stream": [1280, {}, 60]},
            "steam:4": None,
        })
        self.assertEqual(server.load_choices()["display"], {GAME: {"tv": TV}})
