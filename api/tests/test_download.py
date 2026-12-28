"""peer_download.py on a machine that has never run it. No network."""
import tempfile
import unittest
from pathlib import Path

from api import research  # noqa: F401  puts scripts/research on the path
import peer_download


class Indexes(unittest.TestCase):
    def test_creates_the_missing_cache_folder(self):
        class Store:
            cache = None
            def fetch(self, url):
                return b"index"

        with tempfile.TemporaryDirectory() as tmp:
            Store.cache = Path(tmp) / "not" / "there"
            peer_download.indexes(Store())
            self.assertEqual(len(list(Store.cache.glob("*.idx"))), len(peer_download.QUARTERS))
