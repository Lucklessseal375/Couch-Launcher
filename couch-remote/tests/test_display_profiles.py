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

    def write(self, **saved):
        self.choices.write_text(json.dumps(saved), encoding="utf-8")

    def test_tv_modes_keep_the_format_older_versions_read(self):
        self.write(display={GAME: TV})
        with mock.patch.dict(server.STREAM, on=True), mock.patch.object(server.display, "modes", return_value=[tuple(STREAM)]), \
                mock.patch.object(server.display, "restore"):
            server.set_game_mode(GAME, STREAM)
        saved = json.loads(self.choices.read_text(encoding="utf-8"))
        self.assertEqual(saved["display"], {GAME: TV})
        self.assertEqual(saved["display_stream"], {GAME: STREAM})

    def test_launch_uses_the_active_place(self):
        self.write(display={GAME: TV}, display_stream={GAME: STREAM})
        with mock.patch.dict(server.STREAM, on=False):
            self.assertEqual(server.game_mode(GAME), TV)
        with mock.patch.dict(server.STREAM, on=True):
            self.assertEqual(server.game_mode(GAME), STREAM)
            self.assertIsNone(server.game_mode("steam:2"))

    def test_clearing_the_active_place_keeps_the_other(self):
        self.write(display={GAME: TV}, display_stream={GAME: STREAM})
        with mock.patch.dict(server.STREAM, on=True):
            server.set_game_mode(GAME)
        c = server.load_choices()
        self.assertEqual((c["display"], c["display_stream"]), ({GAME: TV}, {}))

    def test_bad_values_are_dropped(self):
        self.write(display={GAME: TV, "steam:2": [1920, 1080], "steam:4": None}, display_stream={GAME: "x"})
        c = server.load_choices()
        self.assertEqual((c["display"], c["display_stream"]), ({GAME: TV}, {}))


if __name__ == "__main__":
    unittest.main()
