"""Paths and settings whose bytes are not valid UTF-8.

RPG Maker games are frequently shipped with Shift-JIS file names. On Linux
those bytes reach Python as lone surrogates, which the UTF-8 encoder rejects.
Every failure below was reproduced before the fix with
``UnicodeEncodeError: 'utf-8' codec can't encode characters ... surrogates
not allowed``.
"""
import tests  # noqa: F401  puts src/ on the path
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from rpgrimoire import casefix, cli, config, library
from rpgrimoire import detect
from tests import fixtures as fx


def shiftjis_game(parent):
    """Create an RM2000 project in a folder whose name is Shift-JIS."""
    raw = os.fsencode(parent) + b'/\x82\xa0\x82\xa2 Game'
    os.mkdir(raw)
    for name in (b'RPG_RT.ldb', b'RPG_RT.lmt', b'RPG_RT.exe'):
        with open(raw + b'/' + name, 'wb') as fh:
            fh.write(b'\0' * 64)
    with open(raw + b'/RPG_RT.ini', 'wb') as fh:
        fh.write(b'[RPG_RT]\nGameTitle=Test\n')
    return raw


class NonUtf8Paths(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.raw = shiftjis_game(self.root)
        self.game = os.fsdecode(self.raw)

    def test_scan_indexes_a_shiftjis_folder(self):
        games = library.scan_root(self.root, 3, 0)
        self.assertEqual([g.engine for g in games], ['rm2k'])
        self.assertEqual(games[0].path, str(Path(self.game).resolve()))

    def test_index_roundtrip_keeps_the_game(self):
        games = library.scan_root(self.root, 3, 0)
        lib = self.root / 'library.json'
        with patch.object(config, 'LIBRARY_FILE', lib), \
                patch.object(config, 'ensure_dirs'):
            library.save_index(games)
            back = library.load_index()
        self.assertEqual([g.gid for g in back], [g.gid for g in games])
        self.assertEqual(back[0].path, games[0].path)

    def test_config_roundtrip_keeps_the_library_path(self):
        target = self.root / 'config.json'
        with patch.object(config, 'CONFIG_FILE', target), \
                patch.object(config, 'ensure_dirs'):
            cfg = config.load()
            cfg['library_paths'] = [self.game]
            config.save(cfg)
            self.assertEqual(config.load()['library_paths'], [self.game])

    def test_casefix_registry_accepts_the_name(self):
        audio = self.raw + b'/Audio/BGM'
        os.makedirs(audio)
        with open(audio + b'/Field.OGG', 'wb') as fh:
            fh.write(b'song')
        self.assertEqual(casefix.apply(self.game, print), 3)
        self.assertEqual(casefix.apply(self.game, print), 0)
        self.assertEqual(casefix.undo(self.game), 3)

    def test_cli_lists_the_game_on_a_strict_stdout(self):
        games = library.scan_root(self.root, 3, 0)
        stream = io.TextIOWrapper(io.BytesIO(), encoding='utf-8',
                                  errors='strict')
        previous = sys.stdout
        sys.stdout = stream
        try:
            cli._widen_stdio()
            cli.cmd_list(SimpleNamespace(json=False), {}, games)
            stream.flush()
        finally:
            sys.stdout = previous
        self.assertIn(b'\xa0', stream.buffer.getvalue())

    def test_gid_is_byte_identical_for_valid_utf8(self):
        plain = self.root / 'Normal Game'
        plain.mkdir()
        expected = hashlib.sha1(
            str(plain.resolve()).encode('utf-8')).hexdigest()[:12]
        self.assertEqual(library.make_gid(plain), expected)


class ConfigBom(unittest.TestCase):
    def test_config_written_with_a_bom_is_still_read(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        target = Path(tmp.name) / 'config.json'
        target.write_bytes(b'\xef\xbb\xbf' + json.dumps(
            {'ui': {'cover_w': 222}}).encode('utf-8'))
        with patch.object(config, 'CONFIG_FILE', target), \
                patch.object(config, 'ensure_dirs'):
            cfg = config.load()
        self.assertEqual(cfg['ui']['cover_w'], 222)


if __name__ == '__main__':
    unittest.main()
