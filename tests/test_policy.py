import tests  # noqa: F401  puts src/ on the path
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from rpgrimoire import detect, runners  # noqa: E402

ALL = {"easyrpg": Path("/e"), "mkxpz": Path("/m"),
       "nwjs": Path("/n"), "wine": Path("/w")}
NO_WINE = dict(ALL, wine=None)
ONLY_WINE = {"easyrpg": None, "mkxpz": None, "nwjs": None, "wine": Path("/w")}
ALL_MV = dict(ALL, nwjs_mv=Path("/mv"))
NOTHING = {k: None for k in ALL}


class TestChoose(unittest.TestCase):
    def test_rm2k_without_video(self):
        self.assertEqual(runners.choose(detect.RM2K, False, "", ALL)[0],
                         runners.EASYRPG)

    def test_rm2k3_with_video_uses_easyrpg(self):
        # Policy reversed on 2026-12-09 (see comment in choose()).
        r, why = runners.choose(detect.RM2K3, True, "", ALL)
        self.assertEqual(r, runners.EASYRPG)
        self.assertIn("skips", why)

    def test_mv_uses_dedicated_nwjs_mv(self):
        r, why = runners.choose(detect.RMMV, False, "", ALL_MV)
        self.assertEqual(r, runners.NWJS_MV)

    def test_mv_without_nwjs_mv_falls_back_to_system(self):
        r, why = runners.choose(detect.RMMV, False, "", ALL)
        self.assertEqual(r, runners.NWJS)

    def test_mz_never_uses_mv_runtime(self):
        r, why = runners.choose(detect.RMMZ, False, "", ALL_MV)
        self.assertEqual(r, runners.NWJS)

    def test_mv_override_wine(self):
        r, why = runners.choose(detect.RMMV, False, "wine", ALL_MV)
        self.assertEqual(r, runners.WINE)

    def test_override_nwjs_mv(self):
        r, why = runners.choose(detect.RMMV, False, "nwjs_mv", ALL_MV)
        self.assertEqual(r, runners.NWJS_MV)

    def test_rm2k_with_video_wine_override(self):
        r, why = runners.choose(detect.RM2K, True, "wine", ALL)
        self.assertEqual(r, runners.WINE)
        self.assertIn("forced", why)

    def test_rm2k_with_video_without_easyrpg(self):
        r, why = runners.choose(detect.RM2K, True, "", ONLY_WINE)
        self.assertEqual(r, runners.WINE)
        self.assertIn("fallback", why)

    def test_rm2k_with_video_without_wine(self):
        r, why = runners.choose(detect.RM2K, True, "", NO_WINE)
        self.assertEqual(r, runners.EASYRPG)
        self.assertIn("skips", why)

    def test_rgss_native(self):
        for e in (detect.RMXP, detect.RMVX, detect.RMVXACE):
            self.assertEqual(runners.choose(e, False, "", ALL)[0],
                             runners.MKXPZ)

    def test_rgss_fallback(self):
        self.assertEqual(runners.choose(detect.RMXP, False, "", ONLY_WINE)[0],
                         runners.WINE)

    def test_nwjs_native(self):
        for e in (detect.RMMV, detect.RMMZ):
            self.assertEqual(runners.choose(e, False, "", ALL)[0],
                             runners.NWJS)

    def test_nwjs_fallback(self):
        self.assertEqual(runners.choose(detect.RMMZ, False, "", ONLY_WINE)[0],
                         runners.WINE)

    def test_override(self):
        self.assertEqual(runners.choose(detect.RM2K, False, "wine", ALL)[0],
                         runners.WINE)

    def test_missing_override_falls_back_to_auto(self):
        self.assertEqual(runners.choose(detect.RM2K, False, "wine",
                                        NO_WINE)[0], runners.EASYRPG)

    def test_nothing_installed(self):
        for e in detect.ALL_ENGINES:
            self.assertEqual(runners.choose(e, False, "", NOTHING)[0], "")

    def test_unknown_engine_tries_wine(self):
        self.assertEqual(runners.choose(detect.UNKNOWN, False, "", ALL)[0],
                         runners.WINE)


if __name__ == "__main__":
    unittest.main()
