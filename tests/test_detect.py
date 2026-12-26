import tests  # noqa: F401  puts src/ on the path
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from rpgrimoire import detect, library, covers  # noqa: E402
from tests import fixtures as fx  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def mk(self, name):
        p = self.root / name
        p.mkdir(parents=True)
        return p


class TestEngines(Base):
    def test_rm2000(self):
        d = detect.detect(fx.rm2k(self.mk("a")))
        self.assertEqual(d.engine, detect.RM2K)
        self.assertIn("RPG_RT.ldb", d.evidence)

    def test_rm2003_by_folders(self):
        self.assertEqual(detect.detect(fx.rm2k3(self.mk("a"))).engine,
                         detect.RM2K3)

    def test_rm2003_by_ini(self):
        p = fx.rm2k(self.mk("a"))
        (p / "RPG_RT.ini").write_text("[RPG_RT]\nGameTitle=RPG Maker 2003\n")
        self.assertEqual(detect.detect(p).engine, detect.RM2K3)

    def test_xp_data(self):
        d = detect.detect(fx.rmxp(self.mk("a")))
        self.assertEqual((d.engine, d.confidence), (detect.RMXP, "high"))

    def test_xp_archive(self):
        d = detect.detect(fx.rmxp(self.mk("a"), archive=True))
        self.assertEqual(d.engine, detect.RMXP)
        self.assertIn("Game.rgssad", d.evidence)

    def test_vx_data(self):
        self.assertEqual(detect.detect(fx.rmvx(self.mk("a"))).engine,
                         detect.RMVX)

    def test_vx_archive(self):
        self.assertEqual(detect.detect(fx.rmvx(self.mk("a"), True)).engine,
                         detect.RMVX)

    def test_vxace_data(self):
        self.assertEqual(detect.detect(fx.rmvxace(self.mk("a"))).engine,
                         detect.RMVXACE)

    def test_vxace_archive(self):
        self.assertEqual(detect.detect(fx.rmvxace(self.mk("a"), True)).engine,
                         detect.RMVXACE)

    def test_vxace_beats_vx(self):
        p = fx.rmvxace(self.mk("a"))
        (p / "Data" / "old.rvdata").write_bytes(b"\0")
        self.assertEqual(detect.detect(p).engine, detect.RMVXACE)

    def test_game_ini_alone(self):
        p = self.mk("a")
        (p / "Game.ini").write_text("[Game]\nLibrary=System\\RGSS301.dll\n")
        d = detect.detect(p)
        self.assertEqual((d.engine, d.confidence), (detect.RMVXACE, "medium"))

    def test_mv_www(self):
        self.assertEqual(detect.detect(fx.rmmv(self.mk("a"))).engine,
                         detect.RMMV)

    def test_mv_raiz(self):
        self.assertEqual(detect.detect(fx.rmmv(self.mk("a"), www=False)).engine,
                         detect.RMMV)

    def test_mz(self):
        d = detect.detect(fx.rmmz(self.mk("a")))
        self.assertEqual(d.engine, detect.RMMZ)
        self.assertTrue(any("rmmz_core" in e for e in d.evidence))

    def test_mz_without_core_with_effects(self):
        p = fx.rmmz(self.mk("a"))
        (p / "js" / "rmmz_core.js").unlink()
        (p / "js" / "rmmz_managers.js").unlink()
        self.assertEqual(detect.detect(p).engine, detect.RMMZ)

    def test_invalid_package_json(self):
        p = fx.rmmv(self.mk("a"))
        (p / "package.json").write_text("{ this is not json")
        self.assertEqual(detect.detect(p).engine, detect.RMMV)

    def test_not_a_game(self):
        self.assertFalse(detect.detect(fx.not_a_game(self.mk("a"))).ok)

    def test_missing_folder(self):
        self.assertFalse(detect.detect(self.root / "nope").ok)

    def test_case_insensitive(self):
        p = self.mk("a")
        (p / "rpg_rt.LDB").write_bytes(b"\0")
        self.assertEqual(detect.detect(p).engine, detect.RM2K)

    def test_lowercase_data(self):
        p = self.mk("a")
        (p / "data").mkdir()
        (p / "data" / "Scripts.rvdata2").write_bytes(b"\0")
        self.assertEqual(detect.detect(p).engine, detect.RMVXACE)


class TestOverride(Base):
    def test_override_wins(self):
        p = fx.rmmv(self.mk("a"))
        (p / ".rpgrimoireengine").write_text("vxace\n")
        self.assertEqual(detect.detect(p).engine, detect.RMVXACE)

    def test_aliases(self):
        for tok, eng in (("2k3", detect.RM2K3), ("MZ", detect.RMMZ),
                         ("vx-ace", detect.RMVXACE), ("xp", detect.RMXP)):
            p = self.mk("o_" + tok)
            (p / ".rpgrimoireengine").write_text(tok)
            self.assertEqual(detect.detect(p).engine, eng, tok)

    def test_override_file_named_before_the_rename(self):
        p = fx.rmmv(self.mk("a"))
        (p / ".rpglengine").write_text("vxace\n")
        found = detect.detect(p)
        self.assertEqual(found.engine, detect.RMVXACE)
        self.assertEqual(found.evidence, [".rpglengine forces rmvxace"])
        (p / ".rpgrimoireengine").write_text("xp\n")     # the new name wins
        self.assertEqual(detect.detect(p).engine, detect.RMXP)

    def test_invalid_override(self):
        p = fx.rmmz(self.mk("a"))
        (p / ".rpgrimoireengine").write_text("unreal")
        self.assertEqual(detect.detect(p).engine, detect.RMMZ)


class TestMovies(Base):
    def test_without_movie(self):
        self.assertEqual(detect.has_real_movies(fx.rm2k(self.mk("a"))), [])

    def test_real_videos(self):
        p = fx.rm2k(self.mk("a"), movies=2)
        self.assertEqual(len(detect.has_real_movies(p)), 2)

    def test_junk_is_ignored(self):
        p = fx.rm2k(self.mk("a"), junk_movies=True)
        self.assertEqual(detect.has_real_movies(p), [])

    def test_mixed_movies(self):
        p = fx.rm2k(self.mk("a"), movies=1, junk_movies=True)
        self.assertEqual(len(detect.has_real_movies(p)), 1)

    def test_lowercase_movie(self):
        p = fx.rm2k(self.mk("a"))
        (p / "movie").mkdir()
        (p / "movie" / "x.mpg").write_bytes(b"\0" * 50_000)
        self.assertEqual(len(detect.has_real_movies(p)), 1)


class TestScan(Base):
    def test_scan(self):
        fx.rm2k(self.mk("A"))
        fx.rmxp(self.mk("B"))
        fx.rmmz(self.mk("C"))
        nested = self.mk("Collection")
        fx.rmvxace(nested / "D")
        fx.rmmv(nested / "E")
        fx.rm2k(self.root / "A" / "backup")
        names = sorted(g.name for g in library.scan_root(self.root, 3, 16384))
        self.assertEqual(names, ["A", "B", "C", "D", "E"])

    def test_depth(self):
        deep = self.root / "1" / "2" / "3" / "4"
        fx.rmmz(deep)
        self.assertEqual(library.scan_root(self.root, 2, 16384), [])
        self.assertEqual(len(library.scan_root(self.root, 4, 16384)), 1)

    def test_merge_preserves(self):
        old = [library.Game(gid="x", path="/p", name="n", engine="rmmv",
                            runner_override="wine", play_count=3)]
        new = [library.Game(gid="x", path="/p", name="n", engine="rmmv")]
        m = library.merge(old, new)
        self.assertEqual(m[0].runner_override, "wine")
        self.assertEqual(m[0].play_count, 3)


class TestCovers(Base):
    def test_xyz_generates_png(self):
        png = covers.decode_xyz(fx.xyz_image(self.root / "t.xyz", 4, 2))
        self.assertIsNotNone(png)
        self.assertTrue(png.startswith(b"\x89PNG"))

    def test_invalid_xyz(self):
        bad = self.root / "bad.xyz"
        bad.write_bytes(b"NOPE" + b"\0" * 20)
        self.assertIsNone(covers.decode_xyz(bad))

    def test_placeholder(self):
        self.assertTrue(covers.placeholder("Test").startswith(b"\x89PNG"))


if __name__ == "__main__":
    unittest.main()
