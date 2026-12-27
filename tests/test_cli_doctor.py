"""Tests for actionable doctor output."""
import tests  # noqa: F401  puts src/ on the path
import io
import sys
import types
import unittest
from contextlib import redirect_stdout
from types import SimpleNamespace
from unittest.mock import patch

from rpgrimoire import cli


def complete_report(value="/usr/bin/example"):
    return {
        "easyrpg": value,
        "nwjs": value,
        "nwjs_mv": value,
        "wine": value,
        "ffmpeg": value,
        "ffprobe": value,
        "mkxpz": value,
    }


def complete_rtp(value="/rtp/example"):
    return {
        "rm2k": value,
        "rm2k3": value,
        "xp": value,
        "vx": value,
        "vxace": value,
    }


class TestDoctorOutput(unittest.TestCase):
    def run_doctor(self, report, rtp=None, net=False):
        output = io.StringIO()
        rtp = complete_rtp() if rtp is None else rtp

        with (
            patch.object(cli.provision, "report", return_value=report),
            patch.object(cli.provision, "rtp_dirs", return_value=rtp),
            patch.object(
                cli,
                "_doctor_gui_lines",
                return_value=["GUI:     test toolkit ok"],
            ),
            redirect_stdout(output),
        ):
            code = cli.cmd_doctor(SimpleNamespace(net=net), {})

        return code, output.getvalue()

    def test_missing_runners_show_actionable_fixes(self):
        code, output = self.run_doctor(complete_report(None))

        self.assertEqual(code, 0)
        self.assertIn(
            "fix: install from the AUR: paru -S easyrpg-player",
            output,
        )
        self.assertIn(
            "run './rpgrimoire doctor --net' to download mkxp-z 2.4.0",
            output,
        )
        self.assertIn(
            "run './rpgrimoire doctor --net' to download NW.js 0.120.0",
            output,
        )
        self.assertIn(
            "dedicated NW.js 0.29.4 for RPG Maker MV",
            output,
        )
        self.assertIn("sudo pacman -S wine", output)
        self.assertIn("sudo pacman -S ffmpeg", output)
        self.assertIn("  easyrpg  missing", output)
        self.assertIn("  nwjs_mv  missing", output)

    def test_present_runners_do_not_show_runner_fixes(self):
        code, output = self.run_doctor(complete_report())

        self.assertEqual(code, 0)
        self.assertNotIn("    fix:", output)
        self.assertIn("GUI:     test toolkit ok", output)

    def test_missing_rtp_shows_destination(self):
        code, output = self.run_doctor(
            complete_report(),
            {
                "rm2k": None,
                "rm2k3": "/rtp/2003",
                "xp": "/rtp/xp",
                "vx": "/rtp/vx",
                "vxace": "/rtp/vxace",
            },
        )

        self.assertEqual(code, 0)
        expected = str(cli.config.RTP_DIR / "2000")
        self.assertIn("place a legally obtained RTP", output)
        self.assertIn(expected, output)


class TestDoctorDownloads(unittest.TestCase):
    def test_net_downloads_only_missing_managed_runners(self):
        report = complete_report()
        report["nwjs"] = None
        report["nwjs_mv"] = None
        output = io.StringIO()

        with (
            patch.object(cli.provision, "report", return_value=report),
            patch.object(
                cli.provision,
                "rtp_dirs",
                return_value=complete_rtp(),
            ),
            patch.object(
                cli,
                "_doctor_gui_lines",
                return_value=["GUI:     test toolkit ok"],
            ),
            patch.object(cli.provision, "fetch_mkxpz") as fetch_mkxpz,
            patch.object(
                cli.provision,
                "fetch_nwjs",
                return_value="/tmp/nwjs/nw",
            ) as fetch_nwjs,
            patch.object(
                cli.provision,
                "fetch_nwjs_mv",
                return_value="/tmp/nwjs-mv/nw",
            ) as fetch_nwjs_mv,
            redirect_stdout(output),
        ):
            code = cli.cmd_doctor(SimpleNamespace(net=True), {})

        self.assertEqual(code, 0)
        fetch_mkxpz.assert_not_called()
        fetch_nwjs.assert_called_once_with({})
        fetch_nwjs_mv.assert_called_once_with({})
        self.assertIn("installed: /tmp/nwjs/nw", output.getvalue())
        self.assertIn("installed: /tmp/nwjs-mv/nw", output.getvalue())

    def test_net_skips_downloads_when_managed_runners_exist(self):
        output = io.StringIO()

        with (
            patch.object(
                cli.provision,
                "fetch_mkxpz",
            ) as fetch_mkxpz,
            patch.object(
                cli.provision,
                "fetch_nwjs",
            ) as fetch_nwjs,
            patch.object(
                cli.provision,
                "fetch_nwjs_mv",
            ) as fetch_nwjs_mv,
            redirect_stdout(output),
        ):
            cli._doctor_download_missing(complete_report(), {})

        fetch_mkxpz.assert_not_called()
        fetch_nwjs.assert_not_called()
        fetch_nwjs_mv.assert_not_called()
        self.assertIn(
            "no managed runner downloads are needed",
            output.getvalue(),
        )


class TestDoctorGui(unittest.TestCase):
    def test_pyside6_is_preferred(self):
        fake_pyside = types.ModuleType("PySide6")
        fake_pyside.__version__ = "6.test"

        with patch.dict(sys.modules, {"PySide6": fake_pyside}):
            lines = cli._doctor_gui_lines()

        self.assertEqual(lines, ["GUI:     PySide6 6.test ok"])

    def test_tkinter_is_reported_as_fallback(self):
        fake_tkinter = types.ModuleType("tkinter")

        with patch.dict(
            sys.modules,
            {"PySide6": None, "tkinter": fake_tkinter},
        ):
            lines = cli._doctor_gui_lines()

        self.assertIn("GUI:     Tkinter ok", lines[0])
        self.assertTrue(any("pyside6" in line for line in lines))

    def test_missing_gui_toolkits_show_install_command(self):
        with patch.dict(
            sys.modules,
            {"PySide6": None, "tkinter": None},
        ):
            lines = cli._doctor_gui_lines()

        output = "\n".join(lines)
        self.assertIn("GUI:     unavailable", output)
        self.assertIn("sudo pacman -S pyside6", output)
        self.assertIn("sudo pacman -S tk", output)


if __name__ == "__main__":
    unittest.main()
