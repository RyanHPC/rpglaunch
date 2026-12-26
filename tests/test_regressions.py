"""Linux launcher regression tests; multimedia tests need ffmpeg and ffprobe."""
import tests  # noqa: F401  puts src/ on the path
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from rpgrimoire import (casefix, cli, config, detect, launcher, library,
                       movies, provision, runners)
from tests import fixtures as fx


class Regression(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = Path(tmp.name)
        self.sf = self.p / 'General MIDI.sf2'
        self.sf.touch()
        self.cfg = {'soundfont': str(self.sf)}

    def test_node_parent_does_not_hide_games(self):
        (self.p/'package.json').write_text('{"name":"tools"}')
        fx.rmxp(self.p/'xp')
        self.assertEqual([g.engine for g in library.scan_root(self.p, 3, 0)], ['rmxp'])

    def test_invalid_json_is_not_a_game(self):
        (self.p/'package.json').write_text('{')
        self.assertFalse(detect.detect(self.p).ok)

    def test_nested_package_keeps_root(self):
        fx.rmmv(self.p)
        (self.p/'package.json').unlink()
        (self.p/'www/package.json').write_text('{"main":"index.html"}')
        self.assertEqual(detect.detect(self.p).entry, 'www/package.json')
        self.assertEqual(runners.plan_nwjs(self.p, {}, 'nw').argv[-1], str(self.p/'www'))

    def test_upper_js(self):
        fx.rmmz(self.p)
        shutil.rmtree(self.p/'effects')
        (self.p/'js').rename(self.p/'JS')
        self.assertEqual(detect.detect(self.p).engine, 'rmmz')

    def test_missing_main_stops_plan(self):
        fx.rmmz(self.p)
        (self.p/'package.json').write_text('{}')
        plan = runners.build(self.p, 'rmmz', 'nwjs', {}, {'nwjs':'nw'}, True)
        self.assertFalse(plan.argv)
        self.assertIn('main', plan.reason)

    def test_casefix_round_trip(self):
        track = self.p/'Audio/BGM/Field.OGG'
        track.parent.mkdir(parents=True)
        track.write_bytes(b'song')
        self.assertEqual(casefix.apply(self.p, print), 3)
        self.assertEqual((self.p/'audio/bgm/field.ogg').read_bytes(), b'song')
        self.assertEqual(casefix.apply(self.p, print), 0)
        self.assertEqual(casefix.undo(self.p), 3)
        self.assertTrue(track.is_file())

    def test_easy_sf(self):
        plan = runners.plan_easyrpg(self.p, self.cfg, 'player')
        self.assertEqual(plan.argv[1:], ['--soundfont', str(self.sf)])

    def test_missing_sf(self):
        self.sf.unlink()
        self.assertEqual(runners.plan_easyrpg(self.p, self.cfg, 'player').argv, ['player'])

    def test_manual_rtp_priority(self):
        with patch.dict(os.environ, RPG2K_RTP_PATH='first:second'), patch.object(
                provision, 'rtp_dirs', return_value={'rm2k':self.p}):
            self.assertEqual(runners.plan_easyrpg(self.p, {}, 'x').env['RPG2K_RTP_PATH'], 'first:second')

    def test_mkxp_generations(self):
        keys = ['xp','vx','vxace']
        with patch.object(provision, 'rtp_dirs', return_value={k:self.p/k for k in keys}):
            for i,k in enumerate(keys, 1):
                f = runners.write_mkxp_json(self.p/'mkxp-z', self.p, 'rm'+k, self.cfg)
                data = json.loads(f.read_text())
                self.assertEqual(data['rgssVersion'], i)
                self.assertEqual(data['RTP'], [str(self.p/k)])
                self.assertEqual(data['midiSoundFont'], str(self.sf))

    def test_directory_not_binary(self):
        with patch.object(provision, '_scan_runner_dir', return_value=None), patch.object(provision,'BUNDLED',{}):
            self.assertIsNone(provision.which('nwjs_mv', {'runner_paths':{'nwjs_mv':str(self.p)}}))

    @patch.object(config, 'PROBLEMS', new_callable=list)
    def test_invalid_config_container(self, problems):
        f = self.p/'config.json'
        f.write_text('[]')
        with patch.object(config,'CONFIG_FILE',f), patch.object(config,'ensure_dirs'):
            self.assertEqual(config.load(),config.DEFAULTS)
        self.assertEqual(len(problems), 1)

    @patch.object(config, 'PROBLEMS', new_callable=list)
    def test_partial_library(self, problems):
        f = self.p/'lib.json'
        f.write_text(json.dumps({'games':[None, {}, library.Game('id','p','n','rmxp').to_dict()]}))
        with patch.object(config,'LIBRARY_FILE',f):
            self.assertEqual(len(library.load_index()),1)
        self.assertEqual(len(problems), 2)

    def test_ambiguous_run(self):
        games = [library.Game('aaa'+x,'p','n','rmxp') for x in '12']
        with patch.object(library,'load_index',return_value=games), patch('builtins.print'):
            self.assertEqual(cli.cmd_run(Mock(target='aaa'),{}), 1)

    def test_failed_spawn_not_counted(self):
        game = library.Game('id',str(self.p),'n','rm2k')
        with patch.object(launcher,'available_runners',return_value={'easyrpg':self.p/'missing'}), patch.object(launcher,'_logger',return_value=(Mock(),(self.p/'log').open('w'))):
            self.assertEqual(launcher.run(game,{}),-1)
            self.assertEqual(game.play_count,0)

    def test_audio_probe_failure(self):
        with patch.object(movies,'_run',return_value=Mock(returncode=1,stdout='')):
            self.assertIsNone(movies.has_audio('probe','file'))

    def test_lost_audio_rejected(self):
        fx.rm2k(self.p,movies=1)
        src = self.p/'Movie/intro0.avi'
        before = src.read_bytes()
        with patch.object(provision,'which',return_value='x'), patch.object(movies,'probe_codec',side_effect=['indeo3','mpeg4']), patch.object(movies,'has_audio',side_effect=[True,False]), patch.object(movies,'transcode',return_value=True):
            self.assertEqual(movies.normalize(self.p,{},Mock())['failed'],1)
            self.assertEqual(src.read_bytes(),before)

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'requires ffmpeg and ffprobe')
    def test_real_avi_validation_preserves_original(self):
        folder = self.p/'Movie'
        folder.mkdir()
        for audio in (False,True):
            src = folder/f'{audio}.avi'
            args = ['ffmpeg','-v','error','-f','lavfi','-i','color=red:size=128x96:rate=10']
            if audio:
                args += ['-f','lavfi','-i','sine=frequency=440','-c:a','pcm_s16le']
            subprocess.run(args+['-t','1','-c:v','flv',str(src)],check=True)
            before = src.read_bytes()
            log = Mock()
            result = movies.normalize(self.p,{'movies':{'min_bytes':1}},log)
            self.assertEqual(result['transcoded'],1,log.call_args_list)
            self.assertEqual(movies.has_audio('ffprobe',src),audio)
            self.assertFalse((self.p / ".rpgrimoire").exists())
            self.assertEqual(before,src.read_bytes())
            src.unlink()

    def test_mkxp_restores_existing_config(self):
        cfg = self.p/'mkxp.json'
        cfg.write_text('// personal preferences')
        exe = self.p/'mkxp-z'
        exe.write_text('#!/bin/sh\ngrep -q rgssVersion "$(dirname "$0")/mkxp.json"\n')
        exe.chmod(0o755)
        game = library.Game('id',str(self.p),'n','rmxp')
        with patch.object(config,'STATE_DIR',self.p), patch.object(launcher,'available_runners',return_value={'mkxpz':exe}), patch.object(launcher,'_logger',return_value=(Mock(),(self.p/'log').open('w'))):
            self.assertEqual(launcher.run(game,{}),0)
            self.assertEqual(cfg.read_text(),'// personal preferences')

    def test_busy_mkxp(self):
        import fcntl
        game = library.Game('id',str(self.p),'n','rmvx')
        log = Mock()
        with (self.p/'mkxp.lock').open('a') as guard, patch.object(config,'STATE_DIR',self.p), patch.object(launcher,'available_runners',return_value={'mkxpz':self.p/'exe'}), patch.object(launcher,'_logger',return_value=(log,(self.p/'log').open('w'))):
            fcntl.flock(guard,fcntl.LOCK_EX)
            self.assertEqual(launcher.run(game,{}),-1)
            self.assertIn('busy',log.call_args.args[0])
            self.assertFalse((self.p/'mkxp.json').exists())
