"""Tests for runner override commands and list output."""
import tests  # noqa: F401  puts src/ on the path
import io
import json
import unittest
from contextlib import redirect_stdout
from types import SimpleNamespace
from unittest.mock import patch

from rpgrimoire import cli, library


class TestRunnerOverrideCommands(unittest.TestCase):
    def setUp(self):
        self.alpha = library.Game(gid="111111aaaaaa", path="/games/alpha",
                                  name="Alpha Game", engine="rmmz",
                                  runner_override="wine")
        self.beta = library.Game(gid="111111bbbbbb", path="/games/beta",
                                 name="Beta Game", engine="rmmv")
        self.games = [self.alpha, self.beta]

    def _patched(self, output=None):
        return (patch.object(library, "load_index", return_value=self.games),
                patch.object(library, "save_index"),
                redirect_stdout(output if output is not None else io.StringIO()))

    def test_set_runner_by_exact_gid(self):
        load, save, out = self._patched()
        with load, save as saved, out:
            code = cli.cmd_set_runner(
                SimpleNamespace(target=self.beta.gid, runner="wine"), {})
        self.assertEqual(code, 0)
        self.assertEqual(self.beta.runner_override, "wine")
        saved.assert_called_once_with(self.games)

    def test_set_runner_by_unique_gid_prefix(self):
        load, save, out = self._patched()
        with load, save as saved, out:
            code = cli.cmd_set_runner(
                SimpleNamespace(target="111111a", runner="nwjs"), {})
        self.assertEqual(code, 0)
        self.assertEqual(self.alpha.runner_override, "nwjs")
        saved.assert_called_once_with(self.games)

    def test_set_runner_by_case_insensitive_name(self):
        load, save, out = self._patched()
        with load, save as saved, out:
            code = cli.cmd_set_runner(
                SimpleNamespace(target="beta game", runner="nwjs_mv"), {})
        self.assertEqual(code, 0)
        self.assertEqual(self.beta.runner_override, "nwjs_mv")
        saved.assert_called_once_with(self.games)

    def test_clear_runner(self):
        load, save, out = self._patched()
        with load, save as saved, out:
            code = cli.cmd_clear_runner(SimpleNamespace(target="Alpha Game"), {})
        self.assertEqual(code, 0)
        self.assertEqual(self.alpha.runner_override, "")
        saved.assert_called_once_with(self.games)

    def test_game_not_found_does_not_save(self):
        output = io.StringIO()
        load, save, out = self._patched(output)
        with load, save as saved, out:
            code = cli.cmd_set_runner(
                SimpleNamespace(target="missing", runner="wine"), {})
        self.assertEqual(code, 1)
        self.assertIn("game not found: missing", output.getvalue())
        self.assertEqual(self.alpha.runner_override, "wine")
        saved.assert_not_called()

    def test_ambiguous_gid_prefix_does_not_save(self):
        output = io.StringIO()
        load, save, out = self._patched(output)
        with load, save as saved, out:
            code = cli.cmd_clear_runner(SimpleNamespace(target="111111"), {})
        self.assertEqual(code, 1)
        text = output.getvalue()
        self.assertIn("ambiguous game: 111111", text)
        self.assertIn(self.alpha.gid, text)
        self.assertIn(self.beta.gid, text)
        self.assertEqual(self.alpha.runner_override, "wine")
        saved.assert_not_called()

    def test_main_parses_set_runner(self):
        load, save, out = self._patched()
        with patch.object(cli.config, "load", return_value={}), \
                load, save as saved, out:
            code = cli.main(["set-runner", "Beta Game", "nwjs_mv"])
        self.assertEqual(code, 0)
        self.assertEqual(self.beta.runner_override, "nwjs_mv")
        saved.assert_called_once_with(self.games)

    def test_main_parses_clear_runner(self):
        load, save, out = self._patched()
        with patch.object(cli.config, "load", return_value={}), \
                load, save as saved, out:
            code = cli.main(["clear-runner", "Alpha Game"])
        self.assertEqual(code, 0)
        self.assertEqual(self.alpha.runner_override, "")
        saved.assert_called_once_with(self.games)


class TestRunnerOverrideList(unittest.TestCase):
    @staticmethod
    def make_game(**changes):
        values = {
            "gid": "abcdef123456",
            "path": "/games/example",
            "name": "Example Game",
            "engine": "rmvxace",
            "confidence": "high",
        }
        values.update(changes)
        return library.Game(**values)

    def test_human_list_shows_saved_override(self):
        game = self.make_game(
            runner_override="wine",
            confidence="low",
            has_movies=True,
            movie_count=2,
        )
        output = io.StringIO()

        with redirect_stdout(output):
            code = cli.cmd_list(
                SimpleNamespace(json=False), {}, [game]
            )

        text = output.getvalue()
        self.assertEqual(code, 0)
        self.assertIn("RPG Maker VX Ace [low]", text)
        self.assertIn("override=wine", text)
        self.assertIn("video x2", text)

    def test_human_list_hides_empty_override(self):
        game = self.make_game()
        output = io.StringIO()

        with redirect_stdout(output):
            code = cli.cmd_list(
                SimpleNamespace(json=False), {}, [game]
            )

        self.assertEqual(code, 0)
        self.assertNotIn("override=", output.getvalue())

    def test_json_list_preserves_runner_override(self):
        game = self.make_game(runner_override="wine")
        output = io.StringIO()

        with redirect_stdout(output):
            code = cli.cmd_list(
                SimpleNamespace(json=True), {}, [game]
            )

        data = json.loads(output.getvalue())
        self.assertEqual(code, 0)
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["runner_override"], "wine")

    def test_empty_library_message_is_english(self):
        output = io.StringIO()

        with redirect_stdout(output):
            code = cli.cmd_list(
                SimpleNamespace(json=False), {}, []
            )

        self.assertEqual(code, 0)
        self.assertEqual(
            output.getvalue(),
            "library is empty; run './rpgrimoire scan'\n",
        )


if __name__ == "__main__":
    unittest.main()
