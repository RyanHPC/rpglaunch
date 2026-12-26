"""A cached runner archive that cannot be extracted must not be reused."""
import tests  # noqa: F401  puts src/ on the path
import io
import os
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from rpgrimoire import config, provision

URL = 'https://dl.nwjs.io/v0.120.0/nwjs-v0.120.0-linux-x64.tar.gz'


def complete_archive(url, dest):
    """Stand in for a finished download of the official NW.js tarball."""
    with tarfile.open(dest, 'w:gz') as tf:
        payload = b'#!/bin/sh\n'
        info = tarfile.TarInfo('nwjs-v0.120.0-linux-x64/nw')
        info.size = len(payload)
        tf.addfile(info, io.BytesIO(payload))
    return True


class CorruptCache(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cache = Path(tmp.name) / 'cache'
        self.runners = Path(tmp.name) / 'runners'
        self.cache.mkdir()
        self.runners.mkdir()

    def test_corrupt_archive_is_discarded_and_downloaded_again(self):
        # A download that was interrupted leaves a truncated file behind.
        (self.cache / Path(URL).name).write_bytes(b'not a tarball')
        with patch.object(config, 'CACHE_DIR', self.cache), \
                patch.object(config, 'RUNNER_DIR', self.runners), \
                patch.object(config, 'ensure_dirs'), \
                patch.object(provision, '_download',
                            side_effect=complete_archive) as download:
            got = provision.fetch_nwjs({})
        self.assertIsNotNone(got, 'the corrupt cache entry blocked recovery')
        self.assertTrue(os.access(got, os.X_OK))
        self.assertEqual(download.call_count, 1)

    def test_unusable_download_is_not_left_in_the_cache(self):
        def broken(url, dest):
            dest.write_bytes(b'still not a tarball')
            return True

        with patch.object(config, 'CACHE_DIR', self.cache), \
                patch.object(config, 'RUNNER_DIR', self.runners), \
                patch.object(config, 'ensure_dirs'), \
                patch.object(provision, '_download', side_effect=broken):
            self.assertIsNone(provision.fetch_nwjs({}))
        self.assertEqual(list(self.cache.iterdir()), [])


if __name__ == '__main__':
    unittest.main()
