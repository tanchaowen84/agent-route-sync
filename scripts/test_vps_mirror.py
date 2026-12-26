"""Run the static mirror example on synthetic, SHA-pinned releases and a loopback reader."""
from datetime import datetime, timedelta, timezone
from functools import partial
import hashlib
import http.client
import http.server
import json
import os
from pathlib import Path
import runpy
import tempfile
import threading
import unittest
from unittest.mock import patch

from build_rules import build
from build_variants import add_variants
from release_files import regular_files
from rule_fixtures import source_inputs, source_versions
from sync_rules import BASE, selected
from test_build_variants import compile_fixture

activate = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'examples/vps/mirror.py'))['activate']
OLD, NEW = 'a' * 40, 'b' * 40


class Reader(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@unittest.skipUnless(os.name == 'posix', 'POSIX symlink example')
class MirrorTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.root, self.source = base / 'mirror', base / 'source'
        self.current = self.root / 'current'
        build(source_inputs(), self.source, source_versions())
        with patch('build_variants.checked', side_effect=compile_fixture):
            add_variants(self.source, 'mihomo', 'sing-box')
        self.original = {name: path.read_bytes() for name, path in regular_files(self.source).items()}

    def release(self, age):
        data = self.original.copy()
        date = (datetime.now(timezone.utc) - timedelta(hours=age)).isoformat()
        data['index.json'] = json.dumps(dict(json.loads(data['index.json']), generated_at_utc=date)).encode()
        manifest = dict(json.loads(data['manifest.json']), generated_at_utc=date)
        manifest['files']['index.json'] = hashlib.sha256(data['index.json']).hexdigest()
        data['manifest.json'] = json.dumps(manifest).encode()
        return data

    def sync(self, sha, data):
        previous = os.readlink(self.current) if self.current.is_symlink() else None

        def fetch(url):
            self.assertEqual(os.readlink(self.current) if self.current.is_symlink() else None, previous)
            self.assertTrue(url.startswith(BASE + sha + '/'))
            return data[url.removeprefix(BASE + sha + '/')]

        return activate(self.root, sha, fetch=fetch)

    def test_full_tree_switch_and_offline_rollback_over_loopback(self):
        old, new = self.release(2), self.release(1)
        self.sync(OLD, old)
        self.assertGreater(len(old), len(selected('all')))
        self.assertEqual(len(old), 53)
        server = self.enterContext(http.server.HTTPServer(
            ('127.0.0.1', 0), partial(Reader, directory=str(self.current))))
        thread = threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True)
        thread.start()
        self.addCleanup(thread.join, 1)
        self.addCleanup(server.shutdown)

        def read(name):
            client = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=2)
            try:
                client.request('GET', '/' + name)
                response = client.getresponse()
                self.assertEqual(response.status, 200)
                return response.read()
            finally:
                client.close()

        for name, data in old.items():
            self.assertEqual(read(name), data)
        self.assertEqual(self.sync(NEW, new)['previous'], OLD)
        self.assertEqual(read('index.json'), new['index.json'])
        self.assertEqual(activate(self.root, OLD, rollback=True, fetch=self.fail)['previous'], NEW)
        self.assertEqual(read('index.json'), old['index.json'])
        self.assertEqual((self.root / NEW / 'index.json').read_bytes(), new['index.json'])

    def test_cold_failure_partial_mix_corruption_time_and_pointer_failure(self):
        old = self.release(2)
        with self.assertRaises(KeyError):
            self.sync(OLD, {})
        self.assertFalse(os.path.lexists(self.current))
        self.sync(OLD, old)
        for case in ('mixed', 'corrupt', 'partial', 'traversal', 'stale', 'future', 'replay'):
            data = self.release({'stale': 49, 'future': -1, 'replay': 3}.get(case, 1))
            if case == 'mixed':
                data['index.json'] = old['index.json']
            if case == 'corrupt':
                data['sing-box/non-cn-ip.srs'] += b'x'
            if case == 'partial':
                del data['LICENSE']
            if case == 'traversal':
                m = json.loads(data['manifest.json'])
                m['files']['../escape'] = '0' * 64
                data['manifest.json'] = json.dumps(m).encode()
            with self.subTest(case=case), self.assertRaises((ValueError, KeyError)):
                self.sync(NEW, data)
            self.assertEqual(os.readlink(self.current), OLD)
            self.assertEqual((self.current / 'index.json').read_bytes(), old['index.json'])
        with patch('os.replace', side_effect=OSError('interrupted')), self.assertRaises(OSError):
            self.sync(NEW, self.release(1))
        self.assertEqual(os.readlink(self.current), OLD)
        (self.root / NEW / 'mihomo/direct.mrs').write_bytes(b'corrupt')
        with self.assertRaises(ValueError):
            activate(self.root, NEW, rollback=True, fetch=self.fail)
        self.assertEqual(os.readlink(self.current), OLD)
