import tests  # noqa: F401  puts src/ on the path
import contextlib
import io
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from rpgrimoire import config, easy_backend as easy, launcher, library, provision, runners


class EasyBackendTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.game = self.base / 'RPG maker G' / 'dreamdevour'
        self.game.mkdir(parents=True)
        self.tool = self.base / 'flatpak'
        self.tool.write_text('''#!/bin/sh
case "$1" in
info) [ "$2" = org.easyrpg.player ] || exit 2; echo ' Version: 0.8.1.1';;
--version) echo 'EasyRPG Player 0.8.1.1';;
run) shift; printf '%s\\n' "$@";;
*) for x in a b c d; do echo "Warning: Sound $x: Format not supported" >&2; done;;
esac
''')
        self.tool.chmod(0o755)
        self.cfg = {'easyrpg': {'backend': 'flatpak', 'encoding': '932'}}
        for mock in (patch.dict(os.environ, {'PATH': str(self.base)}, clear=True),
                     patch.object(config, 'RTP_DIR', self.base / 'rtp'),
                     patch.object(config, 'CACHE_DIR', self.base),
                     patch.object(config, 'LOG_FILE', self.base / 'test.log'),
                     patch.object(config, 'ensure_dirs'),
                     patch.object(provision, 'rtp_dirs', return_value={})):
            mock.start()
            self.addCleanup(mock.stop)

    def test_detection_and_versions(self):
        self.assertEqual(easy.select(self.tool, {}), self.tool)
        self.assertIn('system · 0.8.1.1', easy.describe(self.tool, {}))
        app = easy.select(self.tool, self.cfg)
        self.assertEqual(app, easy.select(None, {}))
        self.assertIn('flatpak · org.easyrpg.player · 0.8.1.1', easy.describe(app, self.cfg))
        self.assertIsNone(easy.select(None, {'easyrpg': {'backend': 'system'}}))

    def test_missing_app(self):
        self.tool.write_text('#!/bin/sh\nexit 1\n')
        self.assertIsNone(easy.select(self.tool, self.cfg))
        game = library.Game('id', str(self.game), 'Dream', 'rm2k3')
        plan = launcher.prepare(game, self.cfg, print, dry=True, avail={'wine': 'wine'})
        self.assertFalse(plan.argv)
        self.tool.unlink()
        self.assertIsNone(easy.select(None, {}))

    def test_sandbox(self):
        config.RTP_DIR.mkdir()
        rtp = self.base / 'RPG Maker 2003 RTP'
        rtp.mkdir()
        (config.RTP_DIR / '2003').symlink_to(rtp)
        other = self.base / 'other rtp'
        other.mkdir()
        os.environ['RPG2K_RTP_PATH'] = str(other)
        plan = runners.plan_easyrpg(self.game, self.cfg, easy.installed())
        args = subprocess.check_output(plan.argv, text=True).splitlines()
        self.assertNotIn('--directory', args)
        self.assertIn(f'--filesystem={self.game}', args)
        for key, path in [('RPG2K3', rtp), ('RPG2K', other)]:
            self.assertIn(f'--filesystem={path}:ro', args)
            self.assertIn(f'--env={key}_RTP_PATH={path}', args)
        self.assertEqual(args[args.index(easy.APP):], [easy.APP, '--project-path',
                         str(self.game), '--save-path', str(self.game), '--encoding', '932'])

    def test_overlay_and_midi(self):
        project = self.base / 'session/project'
        cfg = dict(self.cfg, _project=project)
        with patch.object(runners, 'soundfont', return_value='/usr/share/soundfonts/file.sf2'):
            plan = runners.plan_easyrpg(self.game, cfg, easy.installed())
        self.assertIn(f'--filesystem={project}:ro', plan.argv)
        self.assertIn(f'--filesystem={self.base}/audio/v1:ro', plan.argv)
        self.assertEqual(plan.argv[plan.argv.index('--save-path') + 1], str(self.game))
        self.assertNotIn('--soundfont', plan.argv)
        self.assertIn('SF2', plan.reason)
        font = self.base / 'local font.sf2'
        font.touch()
        cfg['soundfont'] = str(font)
        plan = runners.plan_easyrpg(self.game, cfg, easy.installed())
        self.assertIn(f'--filesystem={font}:ro', plan.argv)
        self.assertEqual(plan.argv[-2:], ['--soundfont', str(font)])

    def test_native_warnings(self):
        game = library.Game('id', str(self.game), 'Dream', 'rm2k3')
        errors = io.StringIO()
        with patch.object(launcher, 'available_runners', return_value={'easyrpg': self.tool}), \
                contextlib.redirect_stderr(errors):
            self.assertEqual(launcher.run(game, {'audio': {'convert': False}}), 0)
        self.assertEqual(errors.getvalue().count('"flatpak"'), 1)
        self.assertEqual(config.LOG_FILE.read_text().count('Format not supported'), 4)
        self.assertEqual(game.play_count, 1)

    def test_no_false_hint(self):
        for count, present in [(2, True), (4, False)]:
            data = b'Warning: Sound X: Format not supported\n' * count
            with patch.object(easy, 'installed', return_value=present), \
                    config.LOG_FILE.open('w') as fh:
                messages = []
                proc = type('Proc', (), {'stdout': io.BytesIO(data)})()
                easy.monitor(proc, fh, 'id', messages.append)
                self.assertFalse(messages)
