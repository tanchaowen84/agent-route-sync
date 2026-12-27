#!/usr/bin/env python3
"""Build one verified routing-data generation; never copy upstream templates."""
import datetime
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import tempfile
import time
import urllib.request
from check_routes import check_routes
from domain_rules import domestic_details, exclude_foreign, matches
from psl_snapshot import SNAPSHOT_SHA256
from public_formats import LOCAL, export
from release_files import regular_files, verify_manifest_files
from rule_catalog import DATASETS, LEGACY_FILES, REPOSITORY

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = json.loads((ROOT / 'sources.json').read_text(encoding='utf-8'))
SOURCES = {key: 'https://raw.githubusercontent.com/' + value['repository'] + '/' + value['ref'] + '/' + value['path'] for key, value in REGISTRY['inputs'].items()}

DOMAIN = re.compile(r'^[-_a-zA-Z0-9]+(?:\.[-_a-zA-Z0-9]+)*$')
# Blocking these, or calling them internal, would lock clients out of rule refresh,
# encrypted DNS or signing in.
MUST_STAY_REACHABLE = ('raw.githubusercontent.com', 'github.com', 'api.github.com', 'www.google.com', 'accounts.google.com',
                       'www.apple.com', 'icloud.com', 'login.microsoftonline.com', 'cloudflare-dns.com', 'dns.google',
                       'challenges.cloudflare.com', 'www.recaptcha.net', 'claude.ai', 'claude.com', 'anthropic.com',
                       'api.anthropic.com', 'chatgpt.com', 'openai.com', 'api.openai.com', 'gemini.google.com')
# A DIRECT route to these fails or shows the user's real address to the service.
MUST_NOT_BE_DIRECT = ('raw.githubusercontent.com', 'www.google.com', 'www.gstatic.com', 'www.wikipedia.org', 'api.github.com',
                      'claude.ai', 'claude.com', 'anthropic.com', 'api.anthropic.com', 'chatgpt.com', 'openai.com',
                      'api.openai.com', 'gemini.google.com')
# Upstream lists move by well under 1% a day, so a large drop means damage rather than news.
MAX_SHRINK = 0.3
COVERAGE_KEYS = ('usable_entries', 'direct_cn_names', 'direct_cn_suffixes')
# The China IP source updates about weekly; two quiet weeks means someone should look.
UPSTREAM_STALE_DAYS = 14


def fetch(url):
    for attempt in range(3):
        try:
            headers = {'User-Agent': 'agentroute-rules-builder'}
            # Anonymous API calls share the CI runner's rate limit. The token never goes to raw downloads.
            if url.startswith('https://api.github.com/') and os.environ.get('GITHUB_TOKEN'):
                headers['Authorization'] = 'Bearer ' + os.environ['GITHUB_TOKEN']
            request = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(request, timeout=30) as response:
                limit = 16 * 1024 * 1024
                data = response.read(limit + 1)
                if not (response.status == 200 and data):
                    raise ValueError('download_invalid')
                if len(data) > limit:
                    raise ValueError('rule_source_too_large')
                # A sized read does not raise when the connection drops early, and a
                # line cut short can still parse: /32 becomes /3.
                declared = response.headers.get('Content-Length')
                if declared and len(data) != int(declared):
                    raise ValueError('download_truncated')
                return data.decode('utf-8')
        except Exception:
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def domains(text):
    exact, suffix = set(), set()
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith(('#', '//')):
            continue
        if line.startswith(('regexp:', 'keyword:')):
            continue
        target = exact if line.startswith('full:') else suffix
        if line.startswith(('full:', 'domain:')):
            line = line.split(':', 1)[1]
        if line.startswith('.'):
            line = line[1:]
            target = suffix
        if not (DOMAIN.fullmatch(line)):
            raise ValueError('invalid_domain_source_line')
        target.add(line.lower())
    return exact, suffix


# Early checks in the standard-library builder. CI separately checks the full pinned PSL.
BROAD_DOMAIN_BASELINE = {'com.cn', 'net.cn', 'org.cn', 'co.uk', 'com.au', 'co.jp'}
LOCAL_PRIVATE_LABELS = {'internal', 'localdomain', 'example', 'invalid', 'localhost', 'test', 'local', 'lan'}


def advertising_domains(text):
    exact, suffix = domains(text)
    if not 1000 <= len(exact) + len(suffix) <= 500000:
        raise ValueError('advertising_dataset_empty_or_oversized')
    for name in exact | suffix:
        if '.' not in name or name in BROAD_DOMAIN_BASELINE:
            raise ValueError('advertising_domain_too_broad')
        try:
            ipaddress.ip_address(name)
        except ValueError:
            pass
        else:
            raise ValueError('advertising_ip_forbidden')
    for host in ('www.baidu.com', 'www.qq.com', 'login.weixin.qq.com', 'www.taobao.com', 'www.jd.com') + MUST_STAY_REACHABLE:
        if matches(host, exact, suffix):
            raise ValueError('advertising_blocks_protected_site')
    if not matches('ad.doubleclick.net', exact, suffix):
        raise ValueError('advertising_coverage_lost')
    return sorted(exact), sorted(suffix)


def private_domains(text):
    exact, suffix = domains(text)
    if not 1 <= len(exact) + len(suffix) <= 10000:
        raise ValueError('private_dataset_empty_or_oversized')
    for name in exact | suffix:
        if ('.' not in name and name not in LOCAL_PRIVATE_LABELS) or name in BROAD_DOMAIN_BASELINE:
            raise ValueError('private_domain_too_broad')
    for host in MUST_STAY_REACHABLE:
        if matches(host, exact, suffix):
            raise ValueError('private_overrides_public_service')
    return exact, suffix


def check_source_versions(versions):
    """Each repository/ref is resolved once, including both domain-list-custom inputs."""
    if set(versions) != SOURCES.keys():
        raise ValueError('source_version_inventory_invalid')
    if any(REGISTRY['inputs']['china_details'][key] != REGISTRY['inputs']['private_domains'][key]
           for key in ('repository', 'ref')):
        raise ValueError('china_details_must_share_private_source')
    pins = {}
    for name, spec in REGISTRY['inputs'].items():
        version = versions[name]
        repo, path = spec['repository'], spec['path']
        sha, date = version.get('commit', ''), version.get('committed_at')
        if (not re.fullmatch(r'[0-9a-f]{40}', sha) or sha == '0' * 40 or not date
                or version.get('repository') != repo or version.get('path') != path
                or version.get('url') != f'https://raw.githubusercontent.com/{repo}/{sha}/{path}'
                or pins.setdefault((repo, spec['ref']), (sha, date)) != (sha, date)):
            raise ValueError(f'invalid_source_pin:{name}')


def build(raw, output, versions=None):
    if set(raw) != SOURCES.keys():
        raise ValueError('rule_source_inventory_invalid')
    # A replay may supply the same pinned inputs in a different insertion order.
    raw = {key: raw[key] for key in SOURCES}
    if versions is not None:
        check_source_versions(versions)
        versions = {key: {field: versions[key][field] for field in
                          ('repository', 'commit', 'committed_at', 'path', 'url')} for key in SOURCES}
    ad_exact, ad_suffix = advertising_domains(raw['advertising_domains'])
    exact, suffix = domains(raw['china_domains'])
    if len(exact) + len(suffix) <= 1000:
        raise ValueError('china_domain_dataset_empty_or_truncated')
    foreign_exact, foreign_suffix = domains(raw['foreign_domains'])
    if len(foreign_exact) + len(foreign_suffix) <= 1000:
        raise ValueError('foreign_domain_dataset_empty_or_truncated')
    if not all(matches(domain, foreign_exact, foreign_suffix) for domain in ('www.google.com', 'github.com')):
        raise ValueError('foreign_domain_coverage_lost')
    suffix.add('16688.com.cn')
    before_domain_count = len(exact) + len(suffix)
    original_suffix = suffix
    exact, suffix = exclude_foreign(exact, suffix, foreign_exact, foreign_suffix)
    excluded_count = before_domain_count - len(exact) - len(suffix)
    if not all(matches(domain, exact, suffix) for domain in
               ('www.baidu.com', 'www.qq.com', 'www.taobao.com', 'www.jd.com')):
        raise ValueError('domestic_domain_would_be_proxied')
    private_exact, private_suffix = private_domains(raw['private_domains'])
    exact.update(private_exact)
    suffix.update(private_suffix | {'local', 'lan', 'home.arpa'})
    exact.add('localhost')
    extra_exact, extra_suffix, details = domestic_details(
        raw['china_details'], original_suffix - suffix, direct=(exact, suffix),
        proxy=(foreign_exact, foreign_suffix), private=(private_exact, private_suffix),
        reject=(ad_exact, ad_suffix))
    exact.update(extra_exact)
    suffix.update(extra_suffix)
    if 'cn' in suffix or any(matches(domain, exact, suffix) for domain in MUST_NOT_BE_DIRECT):
        raise ValueError('foreign_domain_would_be_direct')
    details['psl_sha256'] = SNAPSHOT_SHA256
    details['direct_cn_names'] = sum(name.endswith('.cn') for name in exact | suffix)
    # A feed changing domain: to full: can retain every name and lose its children.
    details['direct_cn_suffixes'] = sum(name.endswith('.cn') for name in suffix)
    if details['direct_cn_suffixes'] < 1000:
        raise ValueError('direct_cn_coverage_lost')
    networks = set(map(str, LOCAL))
    china_network_count = 0
    for line in raw['china_ip'].splitlines():
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        network = ipaddress.ip_network(line, strict=False)
        if network.prefixlen == 0:
            raise ValueError('universal_direct_route_forbidden')
        networks.add(str(network))
        china_network_count += 1
    if china_network_count <= 1000:
        raise ValueError('china_ip_dataset_empty_or_truncated')
    ordered_networks = sorted(networks, key=lambda n: (ipaddress.ip_network(n).version,
                                                      int(ipaddress.ip_network(n).network_address),
                                                      ipaddress.ip_network(n).prefixlen))
    output = Path(output)
    output.mkdir(exist_ok=True)
    rules = ['# Domestic and local DIRECT dataset. Other traffic uses the client proxy.']
    rules += ['DOMAIN,' + name for name in sorted(exact)]
    rules += ['DOMAIN-SUFFIX,' + name for name in sorted(suffix)]
    rules += [('IP-CIDR6' if ':' in network else 'IP-CIDR') + ',' + network
              for network in ordered_networks]
    (output / 'direct.list').write_bytes(('\n'.join(rules) + '\n').encode("utf-8"))
    (output / 'direct.domains').write_bytes(('\n'.join(sorted(exact) + ['.' + name for name in sorted(suffix)]) + '\n').encode("utf-8"))
    (output / 'private.domains').write_bytes(('\n'.join(sorted(private_exact) + ['.' + name for name in sorted(private_suffix)]) + '\n').encode("utf-8"))
    # Preserve the exact foreign input used for conflict removal in this build.
    # Consumers must not combine this generation with a moving upstream branch.
    (output / 'proxy-source.txt').write_bytes((raw['foreign_domains']).encode("utf-8"))
    (output / 'direct.ipcidr').write_bytes(('\n'.join(
        ('IP-CIDR6' if ':' in network else 'IP-CIDR') + ',' + network for network in ordered_networks) + '\n').encode("utf-8"))
    source = {'version': 3, 'rules': [{'domain': sorted(exact)},
                                     {'domain_suffix': sorted(suffix)},
                                     {'ip_cidr': ordered_networks}]}
    (output / 'direct.json').write_bytes((json.dumps(source, separators=(',', ':')) + '\n').encode("utf-8"))
    (output / 'reject.domains').write_bytes(('\n'.join(ad_exact + ['.' + name for name in ad_suffix]) + '\n').encode("utf-8"))
    (output / 'reject.list').write_bytes(('\n'.join(['DOMAIN,' + name for name in ad_exact] +
                                                ['DOMAIN-SUFFIX,' + name for name in ad_suffix]) + '\n').encode("utf-8"))
    ad_conditions = ([{'domain': ad_exact}] if ad_exact else []) + ([{'domain_suffix': ad_suffix}] if ad_suffix else [])
    (output / 'reject.json').write_bytes((json.dumps({'version': 3, 'rules': ad_conditions}, separators=(',', ':')) + '\n').encode("utf-8"))
    generated_at = datetime.datetime.now(datetime.timezone.utc).isoformat()
    public_files = export(output, {
        'direct': (exact, suffix), 'proxy': (foreign_exact, foreign_suffix),
        'private': (private_exact, private_suffix), 'reject': (ad_exact, ad_suffix),
    }, ordered_networks, generated_at, {key: details[key] for key in COVERAGE_KEYS})
    manifest = {
        'generated_at_utc': generated_at,
        'scope': 'domestic_direct_and_adblock', 'sources': SOURCES,
        'source_sha256': {name: hashlib.sha256(text.encode()).hexdigest() for name, text in raw.items()},
        'counts': {'exact_domains': len(exact), 'suffix_domains': len(suffix), 'ip_prefixes': len(networks),
                   'adblock_domains': len(ad_exact) + len(ad_suffix),
                   'private_domains': len(private_exact) + len(private_suffix)},
        'excluded_overseas_domain_entries': excluded_count,
        'domestic_details': details,
        'files': {name: hashlib.sha256((output / name).read_bytes()).hexdigest()
                  for name in LEGACY_FILES},
        'application_or_country_groups_generated': False,
        'public_formats_version': 1,
    }
    manifest['files'].update(public_files)
    manifest['schema_version'] = 1
    manifest['source_versions'] = versions or {}
    manifest['skipped_syntax'] = {key: {kind: sum(line.strip().startswith(kind + ':') for line in text.splitlines()) for kind in ('regexp', 'keyword')} for key, text in raw.items() if key != 'china_ip'}
    manifest['freshness_scope'] = 'this_publication_not_upstream_commit_age'
    for name in ['LICENSE', 'sources.json', 'NOTICE.md'] + [copy['path'] for p in REGISTRY['projects'] for copy in p.get('license_copies', [])]:
        data = (ROOT / name).read_bytes()
        (output / name).parent.mkdir(parents=True, exist_ok=True)
        (output / name).write_bytes(data)
        manifest['files'][name] = hashlib.sha256(data).hexdigest()
    (output / 'manifest.json').write_bytes((json.dumps(manifest, indent=2) + '\n').encode("utf-8"))
    if {p.relative_to(output).as_posix() for p in output.rglob('*') if p.is_file()} != set(manifest['files']) | {'manifest.json'}:
        raise ValueError('generation_inventory_invalid')
    return manifest


def dataset_sizes(index):
    return {item['id']: item['resources']['surge']['entries'] for item in index['datasets']}


# One transition from the pre-BGP-only release. Remove after the first successful publish.
# https://github.com/gaoyifan/china-operator-ip/pull/68
# https://github.com/Loyalsoldier/geoip/pull/475
REVIEWED_CN_TRANSITION = {
    'baseline': 'd7bafef641247d219e002e9f54777bf87eaf352a',
    'source': '188fad39574a1f2b200f99810cba4b599821fec2',
    'input_sha256': 'd8f00db886ef354c12234ff97bd68ae05367ec8afeac6e9979255f957900e10a',
    'entries': (9735, 5431),
    'output_sha256': {
        'surge': 'ad0a82176b44fe1e21a7377e2d905e6d6cbd4a9a84c4806c476afc3b059d2e35',
        'mihomo': '50b61369af91caf0aa2d86e7ec1813f1dd1a8b30a6bc55fc08f08edd7ff5a170',
        'sing-box': 'ac49966867ccd2bf89f9b67708897ad796fbfe2c2da90edaf1a2cb5ab90424d7',
    },
}


def reviewed_cn_transition(baseline, manifest, current, counts):
    if not manifest:
        return False
    resources = next(row['resources'] for row in current['datasets'] if row['id'] == 'cn-ip')
    source = manifest['source_versions']['china_ip']
    return source['repository'] == 'Loyalsoldier/geoip' and source['path'] == 'text/cn.txt' and {
        'baseline': baseline,
        'source': source['commit'],
        'input_sha256': manifest['source_sha256']['china_ip'],
        'entries': counts,
        'output_sha256': {key: resource['sha256'] for key, resource in resources.items()},
    } == REVIEWED_CN_TRANSITION


def refuse_large_shrink(previous, current, *, baseline=None, manifest=None):
    """Stop unreviewed drops, including drops in other datasets during a migration."""
    sizes = dataset_sizes(current)
    old = dataset_sizes(previous)
    # Earlier v1 indexes have no detail counters. Losing all .cn detail would
    # otherwise look like a small fluctuation in the much larger direct set.
    if 'domestic_coverage' in previous:
        for key in COVERAGE_KEYS:
            count = previous['domestic_coverage'].get(key)
            size = current.get('domestic_coverage', {}).get(key)
            if any(type(value) is not int or value < 1 for value in (count, size)):
                raise ValueError('invalid_domestic_coverage:' + key)
            old[key], sizes[key] = count, size
    for name, count in old.items():
        size = sizes.get(name, 0)
        if size < count * (1 - MAX_SHRINK):
            detail = f'{name} {count} -> {size}, baseline={baseline}'
            if name == 'cn-ip' and reviewed_cn_transition(baseline, manifest, current, (count, size)):
                print(f'::warning::Reviewed BGP-only transition: {detail}')
                continue
            if __name__ == '__main__':
                print(f'::error::Dataset shrank by over 30%: {detail}')
            raise ValueError('dataset_shrank_too_much:' + name)


def release_baseline(repository):
    """Resolve the target branch before selecting inputs. Only a successful ref listing can prove absence."""
    ref = 'refs/heads/release'
    refs = json.loads(fetch(f'https://api.github.com/repos/{repository}/git/matching-refs/heads/release'))
    if not isinstance(refs, list):
        raise ValueError('invalid_release_ref_listing')
    matches = []
    for entry in refs:
        name = entry['ref']
        obj = entry['object']
        sha = obj['sha']
        if not name.startswith(ref):
            raise ValueError('invalid_release_ref_listing')
        if obj['type'] != 'commit' or not re.fullmatch(r'[0-9a-f]{40}', sha) or sha == '0' * 40:
            raise ValueError('invalid_release_sha')
        if name == ref:
            matches.append(sha)
    if not matches:
        return 'absent', None
    if len(matches) != 1:
        raise ValueError('duplicate_release_ref')
    sha = matches[0]
    index = json.loads(fetch(f'https://raw.githubusercontent.com/{repository}/{sha}/index.json'))
    sizes = dataset_sizes(index)
    if (set(sizes) != set(DATASETS) or len(index['datasets']) != len(sizes)
            or any(type(count) is not int or count < 1 for count in sizes.values())):
        raise ValueError('invalid_release_dataset_sizes')
    return sha, index


def stale_repositories(versions, now):
    limit = now - datetime.timedelta(days=UPSTREAM_STALE_DAYS)
    return sorted({entry['repository'] for entry in versions.values()
                   if datetime.datetime.fromisoformat(entry['committed_at'].replace('Z', '+00:00')) < limit})


def main(output=Path('generated')):
    repository = os.environ.get('AGENTROUTE_RELEASE_REPOSITORY', REPOSITORY)
    baseline, previous = release_baseline(repository)
    heads, raw, versions = {}, {}, {}
    for key, entry in REGISTRY['inputs'].items():
        repo, ref = entry['repository'], entry['ref']
        if (repo, ref) not in heads:
            head = json.loads(fetch('https://api.github.com/repos/' + repo + '/commits/' + ref))
            if not re.fullmatch(r'[a-f0-9]{40}', head['sha']): raise ValueError('invalid_upstream_sha')
            heads[repo, ref] = head['sha'], head['commit']['committer']['date']
        sha, committed_at = heads[repo, ref]
        url = 'https://raw.githubusercontent.com/' + repo + '/' + sha + '/' + entry['path']
        raw[key] = fetch(url)
        versions[key] = {'repository': repo, 'commit': sha, 'committed_at': committed_at, 'path': entry['path'], 'url': url}
    stale = stale_repositories(versions, datetime.datetime.now(datetime.timezone.utc))
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.agentroute-build-', dir=output.parent) as folder:
        staged = Path(folder) / 'candidate'
        manifest = build(raw, staged, versions)
        check_routes(staged, manifest['domestic_details'])
        if previous is not None:
            current = json.loads((staged / 'index.json').read_text(encoding='utf-8'))
            print(json.dumps({'release_baseline': baseline, 'previous': dataset_sizes(previous),
                              'candidate': dataset_sizes(current), 'sources': {key: v['commit'] for key, v in versions.items()}}))
            refuse_large_shrink(previous, current, baseline=baseline, manifest=manifest)
        install_checked_generation(staged, output, manifest['files'])
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as stream:
            stream.write('release_baseline=' + baseline + '\n')
            if stale:
                stream.write('stale_upstreams=' + ','.join(stale) + '\n')
    print(json.dumps({**manifest['counts'], 'domestic_details': manifest['domestic_details'],
                      'stale_upstreams': stale}))


def install_checked_generation(staged, output, files):
    """A failed download, build or coverage check must leave previous outputs untouched."""
    paths = regular_files(staged)
    verify_manifest_files(paths, files)
    if not os.path.lexists(output):
        staged.rename(output)
        return
    # Preserve the local rebuild workflow. Reject unrelated files and symlinks
    # before replacing any bytes. A reader can verify the manifest written last.
    if not regular_files(output).keys() <= paths.keys() or any((output / name).is_dir() for name in paths):
        raise ValueError('generation_inventory_invalid')
    for name in [*files, 'manifest.json']:
        target = output / name
        target.parent.mkdir(parents=True, exist_ok=True)
        paths[name].replace(target)


if __name__ == '__main__':
    main()
