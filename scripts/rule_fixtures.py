"""Synthetic upstream data for offline builds and contract checks."""
import ipaddress


def source_versions():
    from build_rules import REGISTRY
    sha = 'a' * 40
    return {name: {'commit': sha, 'repository': spec['repository'], 'path': spec['path'],
                   'committed_at': '2026-01-01T00:00:00Z',
                   'url': f"https://raw.githubusercontent.com/{spec['repository']}/{sha}/{spec['path']}"}
            for name, spec in REGISTRY['inputs'].items()}


def source_inputs():
    base = int(ipaddress.ip_address('1.0.0.0'))
    ipv6 = int(ipaddress.ip_address('2400::'))
    return {
        'china_domains': '\n'.join(['domain:' + name for name in
            ('baidu.com', 'qq.com', 'taobao.com', 'jd.com', 'asus.com', 'cn', 'alipay.com', 'mi.com', 'ccb.com')]
            + ['domain:domestic' + str(i) + '.example' for i in range(1001)]) + '\n',
        'china_details': '\n'.join(['domain:' + name for name in
            ('qpic.cn', 'qlogo.cn', 'wechatpay.cn', 'alipay.cn', '12306.cn', 'feishu.cn', 'icbc.com.cn', 'boc.cn')]
            + ['domain:domestic' + str(i) + '.cn' for i in range(1001)]) + '\n',
        'foreign_domains': '\n'.join(['domain:' + name for name in
            ('google.com', 'gstatic.com', 'wikipedia.org', 'github.com', 'asus.com', 'ts.net',
             'google.cn', 'c.mi.com', 'ru.ccb.com', 'openai.com')]
            + ['full:foreign' + str(i) + '.example' for i in range(1001)]) + '\n',
        'private_domains': 'full:router.asus.com\ndomain:ts.net\ndomain:lan\n',
        'china_ip': '\n'.join([str(ipaddress.ip_address(base + i)) + '/32' for i in range(1001)]
                              + [str(ipaddress.ip_address(ipv6 + i)) + '/128' for i in range(1001)]) + '\n',
        'advertising_domains': '\n'.join(['domain:doubleclick.net']
            + ['domain:ad' + str(i) + '.example' for i in range(1001)]) + '\n',
    }
