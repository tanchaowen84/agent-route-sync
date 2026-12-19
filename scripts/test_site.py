"""Check the deployed page against public interfaces without starting a browser."""
from html import unescape
import json
from pathlib import Path
import re
import tempfile
import unittest

from build_site import ROOT, SITE, STATIC, build, render, setup_prompt
from rule_catalog import BASE_URL, BUSINESS, CLIENT_FORMATS, GUARD


class SiteTests(unittest.TestCase):
    def test_setup_text_is_the_readme_block(self):
        readme = (ROOT / 'README.md').read_text(encoding='utf-8')
        html = render()
        self.assertIn(f']({SITE})', readme)
        self.assertIn(f'rel="canonical" href="{SITE}"', html)
        text, = re.findall(r'<pre[^>]*>(.*?)</pre>', html, re.DOTALL)
        self.assertEqual(unescape(text), readme.split('```text\n', 1)[1].split('\n```', 1)[0])
        self.assertIn('#agent-prompt"', html)
        self.assertIn('#rule-subscriptions"', html)

    def test_missing_or_ambiguous_consent_fails_closed(self):
        for block in ('', '```text\nfirst\n```\n```text\nsecond\n```'):
            with self.assertRaises(ValueError):
                setup_prompt(f'<a id="agent-prompt"></a>\n{block}\n<a id="rule-subscriptions"></a>')

    def test_all_client_tabs_match_the_public_files(self):
        html = render()
        tabs = re.findall(r'data-client="([^"]+)"', html)
        self.assertCountEqual(tabs, CLIENT_FORMATS)
        data, = re.findall(r'<script id="catalog-data"[^>]*>(.*?)</script>', html, re.DOTALL)
        clients = json.loads(data)
        self.assertCountEqual(clients, tabs)
        readme = (ROOT / 'README.md').read_text(encoding='utf-8')
        for name, fmt in CLIENT_FORMATS.items():
            with self.subTest(client=name):
                client = clients[name]
                info = json.loads((ROOT / 'subscriptions' / f'{name}.json').read_text(encoding='utf-8'))
                self.assertEqual(client['docs'], info['adapter_url'])
                self.assertIn(f"]({client['agent']})", readme)
                self.assertTrue(client['agent'].endswith(f'/master/subscriptions/{name}.json'))
                rules = client['rules']
                self.assertEqual([r['id'] for r in rules], [GUARD.id, *(r.id for r in BUSINESS)])
                for entry, rule in zip(rules, (GUARD, *BUSINESS)):
                    self.assertEqual(entry['url'], BASE_URL + rule.path(fmt))
                    self.assertIn(f"]({entry['url']})", readme)
                    self.assertEqual(entry['action'], rule.action)

    def test_published_files_are_self_contained(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / 'public'
            build(output)
            paths = {p.relative_to(output).as_posix() for p in output.rglob('*') if p.is_file()}
            self.assertEqual(paths, {'.nojekyll', 'index.html', *STATIC})
            html = (output / 'index.html').read_text(encoding='utf-8')
            self.assertNotIn('%%', html)
            for url in re.findall(r'(?:src|srcset)="([^"]+)"', html):
                self.assertTrue(url.startswith('./'))
                self.assertIn(url[2:], paths)
            for name in STATIC:
                self.assertIn(name, html)
            self.assertIn("connect-src 'none'", html)
            self.assertNotIn('unsafe-inline', html)
            with self.assertRaises(FileExistsError):
                build(output)
