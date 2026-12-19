"""Read-only route expectations for current generations. Never emit rules from samples."""
import json

from domain_rules import matches
from public_formats import WEBRTC_KEYWORDS
from rule_catalog import RESOURCE_BY_ID


# Normal domain traffic, no real IP and no device-specific overrides.
SAMPLES = {
    'private': ('router.lan',),
    'reject': ('ad.doubleclick.net',),
    'proxy': ('www.google.cn', 'c.mi.com', 'ru.ccb.com', 'api.openai.com', 'api.github.com'),
    'direct': ('login.weixin.qq.com', 'pay.weixin.qq.com', 'wx.qlogo.cn', 'mmbiz.qpic.cn',
               'wechatpay.cn', 'mobilegw.alipay.com', 'alipay.cn', 'www.alipay.cn',
               'kyfw.12306.cn', 'www.feishu.cn', 'www.icbc.com.cn', 'www.boc.cn'),
    'unlisted': ('agentroute-unknown-domain-probe.cn',),
}


def read_group(directory, identity):
    """Check all domain projections, including exact vs suffix, against the published LIST."""
    rule = RESOURCE_BY_ID[identity]
    source = json.loads((directory / rule.path('sing-box')).read_bytes())
    exact, suffix = set(), set()
    with (directory / rule.path('mihomo')).open(encoding='utf-8') as yaml, \
            (directory / rule.path('surge')).open(encoding='utf-8') as surge:
        if yaml.readline() != 'payload:\n':
            raise ValueError(f'invalid_domain_payload:{identity}')
        for line in surge:
            kind, _, name = line.rstrip('\n').partition(',')
            if kind not in ('DOMAIN', 'DOMAIN-SUFFIX') or not name:
                raise ValueError(f'invalid_domain_rule:{identity}')
            target = exact if kind == 'DOMAIN' else suffix
            value = name if kind == 'DOMAIN' else '+.' + name
            if name in target or yaml.readline() != '  - ' + json.dumps(value) + '\n':
                raise ValueError(f'domain_projection_mismatch:{identity}:mihomo')
            target.add(name)
        if yaml.readline():
            raise ValueError(f'domain_projection_mismatch:{identity}:mihomo')
    expected = [{'domain': sorted(exact)}] if exact else []
    if suffix:
        expected.append({'domain_suffix': sorted(suffix)})
    if source['rules'] != expected:
        raise ValueError(f'domain_projection_mismatch:{identity}:sing-box')
    return exact, suffix


def check_routes(directory, coverage):
    groups = {name: read_group(directory, name) for name in ('private', 'reject', 'proxy', 'direct')}
    exact, suffix = groups['direct']
    if ('cn' in suffix or sum(name.endswith('.cn') for name in exact | suffix) != coverage['direct_cn_names']
            or sum(name.endswith('.cn') for name in suffix) != coverage['direct_cn_suffixes']):
        raise ValueError('invalid_direct_cn_coverage')
    for expected, samples in SAMPLES.items():
        for host in samples:
            actual = next((name for name, rules in groups.items() if matches(host, *rules)), 'unlisted')
            if any(word in host for word in WEBRTC_KEYWORDS):
                actual = 'webrtc-guard'
            if actual != expected:
                raise ValueError(f'route_regression:{host}:{actual}:expected_{expected}')
            if expected == 'proxy' and matches(host, exact, suffix):
                raise ValueError(f'proxy_exception_in_direct:{host}')
