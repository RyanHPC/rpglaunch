import tests  # noqa: F401  puts src/ on the path
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from rpgrimoire import config, runners  # noqa: E402


class TestPlanNwjsMv(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.game = base / "game"
        (self.game / "www").mkdir(parents=True)
        (self.game / "www" / "package.json").write_text("{}", encoding="utf-8")
        self.exe = base / "nw"
        self.exe.write_text("", encoding="utf-8")
        self.cfg = {"nwjs_mv": {"force_egl": True}}

    def tearDown(self):
        self.tmp.cleanup()

    def _plan(self, dry, gid="deadbeef", env_extra=None):
        base_env = {"GLIBC_TUNABLES": ""}
        base_env.update(env_extra or {})
        with (
            patch.object(config, "DATA_DIR", Path(self.tmp.name) / "data"),
            patch.object(config, "CACHE_DIR", Path(self.tmp.name) / "cache"),
            patch.dict(os.environ, base_env),
        ):
            return runners.plan_nwjs_mv(self.game, self.cfg, self.exe,
                                        gid=gid, dry=dry)

    def test_mv_argv(self):
        plan = self._plan(dry=False)
        self.assertEqual(plan.argv[0], str(self.exe))
        self.assertIn("--use-gl=egl", plan.argv)
        self.assertTrue(any(a.startswith("--user-data-dir=")
                            and a.endswith("deadbeef") for a in plan.argv))
        self.assertEqual(plan.argv[-1], str(self.game / "www"))
        self.assertEqual(plan.cwd, str(self.game))
        self.assertEqual(plan.runner, runners.NWJS_MV)

    def test_mv_env(self):
        plan = self._plan(dry=False)
        self.assertIn("glibc.rtld.execstack=2", plan.env["GLIBC_TUNABLES"])
        conf = Path(plan.env["FONTCONFIG_FILE"])
        self.assertTrue(conf.is_file())
        self.assertIn("<cachedir>", conf.read_text(encoding="utf-8"))
        self.assertEqual(plan.env["FONTCONFIG_PATH"], str(conf.parent))

    def test_existing_tunable_is_preserved(self):
        plan = self._plan(dry=False,
                          env_extra={"GLIBC_TUNABLES": "glibc.pid.nowait=1"})
        self.assertIn("glibc.pid.nowait=1", plan.env["GLIBC_TUNABLES"])
        self.assertIn("glibc.rtld.execstack=2", plan.env["GLIBC_TUNABLES"])

    def test_dry_run_does_not_write_fontconfig(self):
        plan = self._plan(dry=True)
        self.assertFalse(Path(plan.env["FONTCONFIG_FILE"]).exists())


if __name__ == "__main__":
    unittest.main()
