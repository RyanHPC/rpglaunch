import tests  # noqa: F401  puts src/ on the path
import io
import tempfile
from contextlib import redirect_stdout
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from rpgrimoire import cli, library


class TestCmdRun(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.game_path = Path(self.tmp.name) / "Game"
        self.game_path.mkdir()

        self.cfg = {
            "movies": {"min_bytes": 16384},
        }

        self.game = library.Game(
            gid=library.make_gid(self.game_path),
            path=str(self.game_path.resolve()),
            name="Game",
            engine="rmmz",
            confidence="high",
            evidence=["package.json"],
            runner_override="wine",
        )

    def tearDown(self):
        self.tmp.cleanup()

    def args(self, runner=None, dry_run=False):
        return SimpleNamespace(
            target=str(self.game_path),
            runner=runner,
            dry_run=dry_run,
        )

    def test_path_reuses_indexed_override(self):
        seen = {}

        def fake_run(game, cfg, wait):
            seen["override"] = game.runner_override
            return 0

        with (
            patch.object(library, "load_index", return_value=[self.game]),
            patch.object(library, "save_index") as save,
            patch.object(cli.launcher, "run", side_effect=fake_run),
        ):
            result = cli.cmd_run(self.args(), self.cfg)

        self.assertEqual(result, 0)
        self.assertEqual(seen["override"], "wine")
        self.assertEqual(save.call_args.args[0][0].runner_override, "wine")

    def test_command_line_runner_is_temporary(self):
        seen = {}

        def fake_run(game, cfg, wait):
            seen["override_durante_execucao"] = game.runner_override
            game.runner = "nwjs"
            game.play_count += 1
            return 0

        with (
            patch.object(library, "load_index", return_value=[self.game]),
            patch.object(library, "save_index") as save,
            patch.object(cli.launcher, "run", side_effect=fake_run),
        ):
            result = cli.cmd_run(
                self.args(runner="nwjs"), self.cfg
            )

        saved_game = save.call_args.args[0][0]

        self.assertEqual(result, 0)
        self.assertEqual(
            seen["override_durante_execucao"], "nwjs"
        )
        self.assertEqual(saved_game.runner_override, "wine")
        self.assertEqual(saved_game.runner, "nwjs")
        self.assertEqual(saved_game.play_count, 1)

    def test_dry_run_does_not_save_temporary_override(self):
        plan = SimpleNamespace(
            runner="nwjs",
            argv=["nw", "."],
            cwd=str(self.game_path),
            reason="forced by user: nwjs",
            env_diff=lambda: {},
        )

        with (
            patch.object(library, "load_index", return_value=[self.game]),
            patch.object(library, "save_index") as save,
            patch.object(cli.launcher, "prepare", return_value=plan),
            redirect_stdout(io.StringIO()),
        ):
            result = cli.cmd_run(
                self.args(runner="nwjs", dry_run=True), self.cfg
            )

        self.assertEqual(result, 0)
        self.assertEqual(self.game.runner_override, "wine")
        save.assert_not_called()

    def test_new_path_is_added_to_index(self):
        detection = SimpleNamespace(
            ok=True,
            engine="rmmz",
            confidence="high",
            evidence=["package.json", "js/rmmz_core.js"],
            notes=[],
            entry="package.json",
        )

        with (
            patch.object(library, "load_index", return_value=[]),
            patch.object(library, "save_index") as save,
            patch.object(cli.detect, "detect", return_value=detection),
            patch.object(
                cli.detect, "has_real_movies", return_value=[]
            ),
            patch.object(cli.launcher, "run", return_value=0),
        ):
            result = cli.cmd_run(self.args(), self.cfg)

        saved = save.call_args.args[0]

        self.assertEqual(result, 0)
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0].gid, library.make_gid(self.game_path))
        self.assertEqual(saved[0].entry, "package.json")


if __name__ == "__main__":
    unittest.main()
