"""Public availability is independent of the status of a build or a client."""
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import yaml

from check_release import inspect_release, main

WORKFLOWS = Path(__file__).resolve().parents[1] / '.github/workflows'


class HealthTests(unittest.TestCase):
    def inspect(self, seconds, *, corrupt=False, mixed=False):
        now = datetime.now(timezone.utc)
        stamp = (now - timedelta(seconds=seconds)).isoformat()
        index = json.dumps({'schema_version': 1, 'generated_at_utc': '' if mixed else stamp}).encode()
        digest = hashlib.sha256(index).hexdigest()
        manifest = {'schema_version': 1, 'generated_at_utc': stamp, 'scope': 'domestic_direct_and_adblock',
                    'files': {'index.json': digest}}
        def fetch(url):
            if url.endswith('/manifest.json'):
                return json.dumps(manifest).encode()
            return b'{}' if corrupt else index
        return inspect_release(fetch, now)

    def test_thresholds_and_failure_exit_codes(self):
        for age, status in ((172800, 'fresh'), (172801, 'stale'), (-300, 'fresh'), (-301, 'future')):
            with self.subTest(age=age):
                result = self.inspect(age)
                self.assertEqual(result['status'], status)
                with patch('check_release.inspect_release', return_value=result), patch('builtins.print'):
                    self.assertEqual(main(), 0 if status == 'fresh' else 1)

    def test_corruption_mixed_generations_and_missing_data(self):
        with self.assertRaisesRegex(ValueError, 'digest_mismatch'):
            self.inspect(0, corrupt=True)
        with self.assertRaisesRegex(ValueError, 'generation_mismatch'):
            self.inspect(0, mixed=True)
        with patch('check_release.inspect_release', side_effect=OSError('offline')), patch('builtins.print'):
            self.assertEqual(main(), 2)

    def test_independent_read_only_monitor(self):
        health = yaml.safe_load((WORKFLOWS / 'freshness.yml').read_text())
        self.assertEqual(health['permissions'], {'contents': 'read'})
        self.assertTrue(health[True]['schedule'])  # YAML 1.1 reads "on" as True
        self.assertNotIn('needs', health['jobs']['check'])
        self.assertEqual(health['jobs']['check']['runs-on'], 'ubuntu-latest')

    def test_macos_runs_the_same_suite_independently_of_the_build(self):
        jobs = yaml.safe_load((WORKFLOWS / 'run.yml').read_text())['jobs']
        test = jobs['test']
        self.assertEqual(test['strategy']['matrix'], {'os': ['ubuntu-latest', 'windows-latest']})
        self.assertEqual(test['runs-on'], '${{ matrix.os }}')
        self.assertNotIn('needs', test)
        mac = jobs['macos']
        self.assertEqual(mac['if'], "github.event_name != 'schedule'")
        self.assertEqual(mac['runs-on'], 'macos-26-intel')
        self.assertNotIn('needs', mac)
        self.assertFalse(mac.get('continue-on-error'))
        self.assertEqual(mac['steps'], test['steps'])
        self.assertEqual(jobs['build']['needs'], 'test')
        self.assertEqual(jobs['validate']['needs'], 'build')
        for job in ('test', 'build', 'validate'):
            self.assertNotIn('if', jobs[job])
            self.assertFalse(jobs[job].get('continue-on-error'))
        self.assertTrue(any('check_route_failure.py' in step.get('run', '') for step in jobs['validate']['steps']))

    def test_only_scheduled_publication_can_skip_macos(self):
        run = yaml.safe_load((WORKFLOWS / 'run.yml').read_text())
        publish = run['jobs']['publish']
        self.assertCountEqual(publish['needs'], ['build', 'validate', 'macos'])
        self.assertEqual(' '.join(publish['if'].split()), (
            "github.ref == 'refs/heads/master' && !cancelled() && "
            "needs.build.result == 'success' && needs.validate.result == 'success' && "
            "((github.event_name == 'schedule' && needs.macos.result == 'skipped') || "
            "((github.event_name == 'push' || github.event_name == 'workflow_dispatch') && "
            "needs.macos.result == 'success'))"
        ))
        self.assertNotIn('allow_shrink', str(run))
