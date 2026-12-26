import tests  # noqa: F401  puts src/ on the path
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from rpgrimoire import asset_names, audio, config, library, launcher, runners


class Assets(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.game = self.base / 'game'
        self.folder = self.game / 'Picture'
        self.folder.mkdir(parents=True)
        self.src = self.folder / 'âXâ|âbâgâëâCâg.xyz'
        self.src.write_bytes(b'original')
        self.log = Mock()

    def inspect(self):
        return asset_names.inspect(self.game, self.log)

    def test_examples_and_mixed_names(self):
        for name in ('ドア', '主人公', '現実部屋', '決定'):
            (self.folder / name.encode('cp932').decode('cp437')).touch()
        for name in ('correct', '日本', 'café', 'âA', 'あ'):
            (self.folder / name).touch()
        self.assertEqual(set(self.inspect().values()),
                         {'スポットライト.xyz', 'ドア', '主人公', '現実部屋', '決定'})

    def test_raw_and_alternatives_only(self):
        for codec in ('cp932', 'euc_jp'):
            raw = '日本'.encode(codec)
            self.assertIn('日本', asset_names.candidates(raw))
            (self.folder / os.fsdecode(raw)).touch()
        self.assertIn('日本', asset_names.candidates('日本'.encode().decode('cp437').encode()))
        self.assertEqual(list(self.inspect()), [self.src])

    def test_collision_and_external_link(self):
        (self.folder / 'スポットライト.png').touch()
        (self.folder / 'nested').symlink_to(self.base)
        self.assertFalse(self.inspect())

    def test_opt_in_without_audio(self):
        with patch.object(config, 'CACHE_DIR', self.base):
            # Default: on (the GUI path cannot pass a flag).
            cfg = {'audio': {'convert': False}}
            view = audio.scan(self.game, 'rm2k', 'easyrpg', cfg, self.log, self.base)['_project']
            alias = view / 'Picture/スポットライト.xyz'
            self.assertTrue(alias.is_symlink())
            self.assertEqual(alias.resolve(), self.src)
            self.assertEqual(list(self.folder.iterdir()), [self.src])
            # Opt-out via config.
            off = {'audio': {'convert': False}, 'easyrpg': {'fix_asset_names': False}}
            self.assertEqual(audio.scan(self.game, 'rm2k', 'easyrpg', off, self.log, self.base), {})

    def test_converted_alias(self):
        wav = self.base / 'converted.wav'
        wav.touch()
        sound = self.game / 'Sound'
        sound.mkdir()
        src = sound / 'îêÆΦ.wma'
        src.touch()
        view = self.base / 'project'
        audio.project(self.game, view, {src: wav}, self.inspect())
        self.assertEqual((view / 'Sound/決定.wav').resolve(), wav)
        self.assertTrue(src.exists())

    def test_supervised_cleanup(self):
        game = library.Game('a', str(self.game), 'g', 'rm2k')
        views = []

        def start(argv, **kwargs):
            view = Path(argv[argv.index('--project-path') + 1])
            views.append(view)
            self.assertTrue((view / 'Picture/スポットライト.xyz').is_file())
            self.assertEqual(argv[argv.index('--save-path') + 1], str(self.game))
            return Mock(wait=lambda: 0)

        cfg = {'audio': {'convert': False}, 'easyrpg': {'warn_formats': False}}
        with patch.object(config, 'CACHE_DIR', self.base), \
                patch.object(launcher, '_logger', return_value=(self.log, Mock())), \
                patch.object(launcher, 'available_runners', return_value={runners.EASYRPG: 'player'}), \
                patch.object(launcher.subprocess, 'Popen', side_effect=start):
            self.assertEqual(launcher.run(game, cfg), 0)
        self.assertFalse(views[0].exists())
        self.assertEqual(self.src.read_bytes(), b'original')

    def test_partial_rescan(self):
        game = library.Game('a', '/offline', 'g', 'rm2k', play_count=7, runner_override='wine')
        kept = library.merge([game], [])
        back = library.merge(kept, [library.Game('a', '/offline', 'g', 'rm2k')])
        self.assertEqual([(g.play_count, g.runner_override) for g in back], [(7, 'wine')])

    def test_checks_report_alias_without_launch(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from rpgrimoire import cli
        from tests import fixtures
        fixtures.rm2k(self.game)
        for command in ('diagnose', 'audio-check'):
            output = StringIO()
            with patch.object(library, 'load_index', return_value=[]), \
                    patch.object(launcher, 'available_runners', return_value={}), \
                    patch.object(launcher, 'run') as run, redirect_stdout(output):
                args = type('Args', (), dict(cmd=command, target=str(self.game), runner=None, show=[]))
                self.assertEqual(cli.cmd_run(args, {'movies': {'min_bytes': 1}}), 0)
                run.assert_not_called()
            self.assertIn('スポットライト', output.getvalue())
            self.assertEqual(list(self.folder.iterdir()), [self.src])

    def test_restore_disabled(self):
        from rpgrimoire import cli
        with patch('sys.stderr'):
            self.assertEqual(cli.cmd_movies(Mock(path=self.game, restore=True), {}), 2)

    def test_undo_parser(self):
        from rpgrimoire import cli
        with patch.object(cli.casefix, 'undo', return_value=0) as undo, \
                patch('builtins.print'), patch.object(config, 'load', return_value={}):
            self.assertEqual(cli.main(['casefix', str(self.game), '--undo']), 0)
        undo.assert_called_once_with(self.game)
