"""Probe a generated guard and proxy outages on a loopback-only sing-box fixture."""
import argparse
from contextlib import closing
import http.client
import ipaddress
import json
from pathlib import Path
import tempfile
import threading
import time

from check_sing_box_dns import CN4, CN6, OTHER4, OTHER6, LOOPBACK, config_for, http_host, marker, routed, running_core


def blocked(port, log, target, destination_port, events, *, outage=False):
    offset = log.stat().st_size
    events.clear()
    with closing(http.client.HTTPConnection(LOOPBACK, port, timeout=3)) as conn:
        conn.set_tunnel(target, destination_port)
        try:
            conn.connect()
            conn.sock.sendall(b'probe\n')
            if conn.sock.recv(256):
                raise ValueError('unexpected successful probe')
        except TimeoutError:
            raise  # Silence alone is inconclusive.
        except OSError:
            pass  # Require positive evidence below.
    endpoint = f'{target}:{destination_port}'
    expected = [('PROXY', endpoint)] if outage else []
    reason = 'unexpected status: 502' if outage else 'rule_set=sr-webrtc-guard => reject'
    deadline = time.monotonic() + 1
    while time.monotonic() < deadline:
        evidence = log.read_bytes()[offset:].decode(errors='replace')
        if f'inbound connection to {endpoint}' in evidence and reason in evidence:
            if events == expected and 'outbound/http[DIRECT]' not in evidence:
                return
            break
        time.sleep(0.01)
    raise ValueError(f'expected {reason}, got {events}, {evidence}')


def verify(binary, generated):
    guard = json.loads((generated / 'sing-box/webrtc-guard.json').read_bytes())['rules']
    events = []
    failure = threading.Event()
    with tempfile.TemporaryDirectory(prefix='agentroute-failure-') as tmp, marker('DIRECT', events) as direct, \
            marker('PROXY', events, failure) as proxy:
        work = Path(tmp)
        config = config_for(work, {'DIRECT': direct, 'PROXY': proxy}, {'unused.invalid': [OTHER4]})
        config['log']['level'] = 'debug'
        sets = {row['tag']: row for row in config['route']['rule_set']}
        sets['sr-webrtc-guard']['rules'] = guard
        sets['sr-direct']['rules'] = [{'domain': ['stun.example', 'collision.example']}]
        sets['sr-proxy']['rules'] = [{'domain': ['collision.example']}]
        with running_core(binary, work, config) as (_, port, log):
            for target in (CN4, http_host(ipaddress.ip_address(CN6)), '223.5.5.5'):
                blocked(port, log, target, 3478, events)
            blocked(port, log, 'stun.example', 9000, events)
            for value in ('collision.example', OTHER4, OTHER6):
                address = value if value.endswith('.example') else ipaddress.ip_address(value)
                host = value if isinstance(address, str) else http_host(address)
                routed(port, log, address, 'PROXY', host)
                failure.set()
                blocked(port, log, host, 9000, events, outage=True)
                routed(port, log, ipaddress.ip_address(CN6), 'DIRECT', f'[{CN6}]')
                failure.clear()
                routed(port, log, address, 'PROXY', host)
        # Negative control: a refresh that silently replaces the proxy list with
        # valid but irrelevant data can expose a lower-priority DIRECT rule.
        original = sets['sr-proxy']['rules']
        sets['sr-proxy']['rules'] = [{'domain': ['other.example']}]
        with running_core(binary, work, config) as (_, port, log):
            routed(port, log, 'collision.example', 'DIRECT', 'collision.example')
        sets['sr-proxy']['rules'] = original
        with running_core(binary, work, config) as (_, port, log):
            routed(port, log, 'collision.example', 'PROXY', 'collision.example')
        # A missing required local file must not silently become an empty ruleset.
        sets['sr-proxy'].clear()
        sets['sr-proxy'].update(type='local', tag='sr-proxy', format='source', path='missing.json')
        try:
            with running_core(binary, work, config):
                raise ValueError('started with missing rules')
        except RuntimeError as error:
            if 'missing.json' not in str(error):
                raise
    return {'guard_rejections': 4, 'proxy_failure_and_recovery': 3,
            'negative_control_overwritten_proxy_list': 'DIRECT', 'restored': 'PROXY',
            'missing_file_start_refused': True}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sing-box', required=True, type=Path)
    parser.add_argument('--generated', required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(str(args.sing_box.resolve()), args.generated)))
