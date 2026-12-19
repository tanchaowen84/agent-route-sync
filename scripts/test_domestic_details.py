"""Never infer a catch-all, a sibling or an advertised subdomain from a missing parent."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import build_rules
from build_rules import build, check_source_versions, refuse_large_shrink
from check_routes import check_routes
from domain_rules import domestic_details, matches, parse_details
from rule_fixtures import source_inputs, source_versions


class DetailSelectionTests(unittest.TestCase):
    filler = ''.join(f'domain:unrelated{i}.test\n' for i in range(1000))

    def select(self, text, **changes):
        settings = dict(removed={'cn'}, direct=(set(), set()), private=(set(), set()),
                        proxy=(set(), {'google.cn'}), reject=(set(), set()))
        return domestic_details(self.filler + text, **{**settings, **changes})

    def test_tag_grammar_case_deduplication_and_skipped_syntax(self):
        exact, suffix, flagged = parse_details(
            '# note\n// note\nregexp:.+\\.cn$:@cn\nkeyword:x\ndomain:cn\n'
            'full:Wx.Site.CN:@cn\nfull:wx.site.cn\ndomain:site.cn\n'
            'domain:log.site.cn:@ads,@telemetry\nfull:x.cn:@!cn\ndomain:unknown.cn:@new\n')
        self.assertEqual(exact, {'wx.site.cn'})
        self.assertEqual(suffix, {'site.cn'})
        self.assertEqual(flagged, {'log.site.cn', 'x.cn', 'unknown.cn'})

    def test_invalid_lines_and_truncated_input_stop_the_build(self):
        for line in ('site.cn', 'include:cn', 'domain:.cn', 'full:.x.cn', 'domain:x..cn',
                     'domain:*.xyz.cn', 'domain:foo.cn:', 'domain:www.cn:@cn,', 'domain:www.cn:@cn:@ads',
                     'domain:foo.cn #bad', 'full:192.0.2.1', 'domain:bad-.cn',
                     'full:' + 'a' * 64 + '.cn', 'domain:' + ('long.' * 51) + 'cn'):
            with self.subTest(line=line), self.assertRaisesRegex(ValueError, 'invalid_china_detail_line'):
                self.select(line)
        for text in ('', 'domain:a.cn\n' * 1100, 'domain:a.cn:@ads\n' * 1100):
            with self.assertRaisesRegex(ValueError, 'china_details_empty_truncated'):
                domestic_details(text, set(), direct=None, proxy=None, private=None, reject=None)

    def test_only_strict_children_of_non_proxy_parents_are_eligible(self):
        roots = {'shop.com', 'proxy.net', 'blocked.com', 'inside.foreign.com'}
        proxy = ({'proxy.net'}, {'api.shop.com', 'blocked.com', 'foreign.com'})
        text = ('domain:shop.com\ndomain:other.com\ndomain:notshop.com\nfull:pay.shop.com\n'
                'domain:cdn.shop.com\ndomain:api.shop.com\nfull:x.api.shop.com\n'
                'domain:cdn.proxy.net\nfull:cdn.blocked.com\ndomain:cdn.inside.foreign.com\n')
        exact, suffix, report = self.select(text, removed=roots, proxy=proxy)
        self.assertEqual((exact, suffix), ({'pay.shop.com'}, {'cdn.shop.com'}))
        self.assertEqual(report['pruned_parents'], 1)
        self.assertFalse(matches('child.pay.shop.com', exact, suffix))
        self.assertTrue(matches('child.cdn.shop.com', exact, suffix))

    def test_existing_hits_and_protected_subtrees_are_untouched(self):
        details = ('domain:a.cn\ndomain:b.cn\ndomain:c.cn\nfull:d.cn\ndomain:e.cn\n'
                   'full:f.cn\ndomain:g.cn\ndomain:h.cn\ndomain:j.cn\nfull:stun.site.cn\n')
        exact, suffix, _ = self.select(details, direct=({'a.cn'}, {'b.cn'}),
                                      private=({'login.c.cn'}, {'d.cn'}),
                                      proxy=({'id.e.cn', 'f.cn'}, {'proxy.g.cn'}),
                                      reject=({'h.cn'}, {'j.cn'}))
        self.assertEqual((exact, suffix), (set(), set()))

    def test_conflicts_below_narrow_to_exact_without_implicit_children(self):
        details = ('domain:pay.cn\ndomain:cdn.cn\ndomain:data.cn\ndomain:skip.cn\n'
                   'full:ad.pay.cn:@ads\ndomain:skip.cn:@cn,@telemetry\n'
                   'domain:login.skip.cn\nfull:literal.cn\ndomain:clean.cn:@cn\n')
        exact, suffix, report = self.select(details, reject=({'tracker.cdn.cn'}, {'log.data.cn'}))
        self.assertEqual(exact, {'pay.cn', 'cdn.cn', 'data.cn', 'literal.cn'})
        self.assertEqual(suffix, {'clean.cn'})
        self.assertEqual(report['narrowed_to_exact'], 3)
        for host in ('ad.pay.cn', 'www.pay.cn', 'tracker.cdn.cn', 'log.data.cn', 'a.log.data.cn',
                     'login.skip.cn', 'skip.cn', 'www.literal.cn'):
            self.assertFalse(matches(host, exact, suffix), host)

    def test_public_private_and_wildcard_suffix_boundaries(self):
        text = ('domain:edu.cn\nfull:gov.cn\ndomain:amazonaws.com.cn\ndomain:x.edu.cn\n'
                'domain:github.io\ndomain:tenant.github.io\nfull:foo.ck\ndomain:x.foo.ck\n'
                'domain:kawasaki.jp\ndomain:x.kawasaki.jp\ndomain:com.cn\n')
        exact, suffix, _ = self.select(text, removed={'cn', 'io', 'ck', 'jp'})
        self.assertEqual((exact, suffix), (set(), {'x.edu.cn', 'tenant.github.io', 'x.foo.ck'}))


class DetailBuildTests(unittest.TestCase):
    def test_one_revision_per_repository_and_only_registered_paths(self):
        versions = source_versions()
        check_source_versions(versions)
        for key, value in (('path', 'cn.txt'), ('commit', 'b' * 40),
                           ('committed_at', '2026-01-02T00:00:00Z'), ('url', 'https://example.org/list')):
            changed = source_versions()
            changed['china_details'][key] = value
            if key == 'commit':
                row = changed['china_details']
                row['url'] = row['url'].replace('a' * 40, value)
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'invalid_source_pin'):
                check_source_versions(changed)
        versions.pop('china_details')
        with self.assertRaisesRegex(ValueError, 'source_version_inventory_invalid'):
            check_source_versions(versions)

    def test_failed_detail_fetch_does_not_build_or_stage_a_generation(self):
        raw = source_inputs()
        def fetch(url):
            if '/commits/' in url:
                return json.dumps({'sha': 'b' * 40, 'commit': {'committer': {'date': '2026-12-01T00:00:00Z'}}})
            if url.endswith('/geolocation-cn.txt'):
                raise OSError('detail unavailable')
            return raw['china_domains']

        with tempfile.TemporaryDirectory() as folder, \
             patch.object(build_rules, 'release_baseline', return_value=('absent', None)), \
             patch.object(build_rules, 'fetch', fetch):
            output = Path(folder) / 'candidate'
            with self.assertRaisesRegex(OSError, 'detail unavailable'):
                build_rules.main(output)
            self.assertFalse(output.exists())
            raw.pop('china_details')
            with self.assertRaisesRegex(ValueError, 'rule_source_inventory_invalid'):
                build(raw, output)
            self.assertFalse(output.exists())

    def test_manifest_input_order_is_reproducible(self):
        raw, pins = source_inputs(), source_versions()
        reversed_pins = {key: dict(reversed(list(pins[key].items()))) for key in reversed(pins)}
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            with patch('build_rules.datetime.datetime') as clock:
                clock.now.return_value.isoformat.return_value = '2026-01-02T00:00:00Z'
                build(raw, root / 'first', pins)
                build(dict(reversed(list(raw.items()))), root / 'second', reversed_pins)
            self.assertEqual((root / 'first/manifest.json').read_bytes(), (root / 'second/manifest.json').read_bytes())

    def test_detail_regression_cannot_hide_inside_a_large_direct_set(self):
        base = {'datasets': [{'id': 'direct', 'resources': {'surge': {'entries': 100000}}}]}
        counts = {'usable_entries': 8000, 'direct_cn_names': 2000, 'direct_cn_suffixes': 1800}
        previous = dict(base, domestic_coverage=counts)
        refuse_large_shrink(base, previous)
        for field, value in counts.items():
            def current(size):
                return dict(base, domestic_coverage={**counts, field: size})
            refuse_large_shrink(previous, current(value * 7 // 10))
            with self.assertRaisesRegex(ValueError, 'dataset_shrank_too_much:' + field):
                refuse_large_shrink(previous, current(value * 7 // 10 - 1))
            for invalid in (None, True, -1, '2000'):
                with self.assertRaisesRegex(ValueError, 'invalid_domestic_coverage:'):
                    refuse_large_shrink(previous, current(invalid))

    def test_real_output_regression_checks_do_not_inject_the_samples(self):
        for change in ('missing', 'proxy', 'reject', 'private'):
            raw = source_inputs()
            if change == 'missing':
                raw['china_details'] = raw['china_details'].replace('domain:qpic.cn\n', '')
            else:
                key = {'proxy': 'foreign_domains', 'reject': 'advertising_domains', 'private': 'private_domains'}[change]
                raw[key] += 'domain:qpic.cn\n'
            with self.subTest(change=change), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                result = build(raw, root)
                with self.assertRaisesRegex(ValueError, 'route_regression:mmbiz.qpic.cn'):
                    check_routes(root, result['domestic_details'])

    def test_proxy_loss_cannot_reinstate_the_cn_umbrella(self):
        raw = source_inputs()
        raw['foreign_domains'] = raw['foreign_domains'].replace('domain:google.cn\n', '')
        with tempfile.TemporaryDirectory() as folder, self.assertRaisesRegex(ValueError, 'foreign_domain_would_be_direct'):
            build(raw, Path(folder))

    def test_full_only_conversion_cannot_silently_lose_all_children(self):
        raw = source_inputs()
        raw['china_details'] = raw['china_details'].replace('domain:', 'full:')
        with tempfile.TemporaryDirectory() as folder, self.assertRaisesRegex(ValueError, 'direct_cn_coverage_lost'):
            build(raw, Path(folder))
