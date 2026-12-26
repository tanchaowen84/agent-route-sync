"""Isolated samples only. Point AGENTROUTE_TEST_SING_BOX at the local test binary for runtime cases."""
from contextlib import closing, contextmanager
import http.client
import ipaddress
from itertools import permutations, product
import json
import os
from pathlib import Path
import re
import select
import socket
import socketserver
import struct
import tempfile
import threading
import time
import unittest

import yaml

from check_sing_box_dns import LOOPBACK, marker, running_listeners
from rule_catalog import BUSINESS

EXAMPLES = Path(__file__).resolve().parents[1] / 'examples/vps'
BINARY = os.environ.get('AGENTROUTE_TEST_SING_BOX') if os.name == 'posix' else None


def sample(name):
    return json.loads((EXAMPLES / (name + '.json')).read_bytes())


def listener(tag, protocol='http'):
    return {'type': protocol, 'tag': tag, 'listen': LOOPBACK, 'listen_port': 0}


def local_rules(work, config):
    folder = work / 'sing-box'
    folder.mkdir(exist_ok=True)
    for item in config['route']['rule_set']:
        name = item['tag'].removeprefix('ar-')
        rule = {
            'private': {'domain': ['internal.example']},
            'reject': {'domain': ['ad.example']},
            'direct': {'domain': ['shop.example', 'other.example']},
            'proxy': {'domain': ['work.example', 'collision.example']},
            'cn-ip': {'ip_cidr': ['203.0.113.0/24']},
        }[name]
        (folder / (name + '.json')).write_text(json.dumps({'version': 3, 'rules': [rule]}))


class ConfigTests(unittest.TestCase):
    def test_app_only_and_same_file_policies(self):
        app = sample('app')
        self.assertEqual(app['inbounds'], [dict(listener('app'), listen_port=18080)])
        self.assertEqual(app['route']['final'], 'PROXY')
        self.assertEqual([item['path'] for item in app['route']['rule_set']],
                         [rule.path('sing-box') for rule in BUSINESS])
        self.assertEqual([(r['rule_set'], r.get('outbound', r['action'].upper())) for r in app['route']['rules']],
                         [('ar-' + rule.id, rule.action) for rule in BUSINESS])
        meta = yaml.safe_load((EXAMPLES / 'mihomo.yaml').read_text(encoding='utf-8'))
        self.assertFalse(meta['allow-lan'])
        self.assertEqual(meta['rules'], ['RULE-SET,ar-' + rule.id + ',' + rule.action +
                                         (',no-resolve' if rule.id == 'cn-ip' else '') for rule in BUSINESS]
                         + ['MATCH,PROXY'])
        for rule in BUSINESS:
            self.assertEqual(meta['rule-providers']['ar-' + rule.id],
                             {'type': 'file', 'behavior': rule.mihomo_behavior, 'path': './' + rule.path('mihomo')})

    def test_scoped_fragments_preserve_existing_listeners_and_final(self):
        for name, inbound in [('inbound', 'clients'), ('egress', 'jobs')]:
            patch = sample(name)
            self.assertNotIn('inbounds', patch)
            self.assertNotIn('final', patch['route'])
            rules = patch['route']['rules']
            for rule in rules:
                if rule.get('type') == 'logical':
                    self.assertEqual(rule['mode'], 'and')
                    rule = rule['rules'][0]
                self.assertEqual(rule['inbound'], inbound)
            self.assertEqual(rules[-1], {'inbound': inbound, 'action': 'reject'})
        self.assertEqual([r['type'] for r in sample('egress')['outbounds']], ['socks', 'socks'])
        dns = sample('inbound')['dns']['rules']
        self.assertTrue(all(rule['inbound'] == 'clients' for rule in dns))
        self.assertEqual(dns[0]['server'], 'trusted-dns')
        self.assertEqual(dns[-1]['rcode'], 'SERVFAIL')

    def test_udp_forwarders_are_fixed_and_loopback_only(self):
        patch = sample('fixed-udp')
        self.assertEqual(len(patch['inbounds']), 2)
        self.assertEqual(len(patch['route']['rules']), 2)
        for port, service in enumerate(('billing', 'build'), start=19181):
            tag = service + '-udp'
            self.assertIn(dict(listener(tag, 'direct'), listen_port=port, network='udp',
                               override_address=service + '.example', override_port=443), patch['inbounds'])
            self.assertIn({'inbound': tag, 'action': 'route', 'outbound': service + '-exit'},
                          patch['route']['rules'])

    def test_xray_mapping_is_a_fragment_with_an_explicit_deny(self):
        xray = sample('xray')
        self.assertEqual(xray['outbounds'], [{'tag': 'deny', 'protocol': 'blackhole', 'settings': {}}])
        rules = xray['routing']['rules']
        self.assertEqual(len(rules), 3)
        for rule, original in zip(rules, sample('egress')['route']['rules']):
            self.assertEqual(rule['inboundTag'], [original['inbound']])
            self.assertEqual(rule['outboundTag'], original.get('outbound', 'deny'))
            if 'domain' in original:
                self.assertEqual(rule['network'], 'tcp')
                self.assertEqual(original['network'], 'tcp')
                self.assertEqual(rule['domain'], ['full:' + original['domain']])
        self.assertEqual(rules[-1]['network'], 'tcp,udp')


class FamilyDNS(socketserver.BaseRequestHandler):
    """Independent A/AAAA replies. Empty tuples are successful NODATA, never SERVFAIL."""
    def handle(self):
        query, udp = self.request
        end = query.index(0, 12) + 1
        labels = []
        offset = 12
        while offset < end - 1:
            size = query[offset]
            labels.append(query[offset + 1:offset + 1 + size])
            offset += 1 + size
        name = b'.'.join(labels).decode()
        kind = int.from_bytes(query[end:end + 2], 'big')
        self.server.queries.append((name, kind))
        answers = self.server.answers[kind]
        if answers == 'timeout':
            return
        flags = 0x8182 if answers is None else 0x8180
        records = b''
        for address in answers or ():
            data = ipaddress.ip_address(address).packed
            records += b'\xc0\x0c' + struct.pack('!HHIH', kind, 1, 60, len(data)) + data
        header = query[:2] + struct.pack('!HHHHH', flags, 1, len(answers or ()), 0, 0)
        udp.sendto(header + query[12:end + 4] + records, self.client_address)


@unittest.skipUnless(BINARY, 'set AGENTROUTE_TEST_SING_BOX for isolated native tests')
class RoutingTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.events = []
        self.exits = [{'type': 'http', 'tag': tag, 'server': LOOPBACK,
                       'server_port': self.enterContext(marker(tag, self.events))}
                      for tag in ('DIRECT', 'PROXY')]

    def probe(self, port, log, host, expected=None, target=None, dest_port=443, lookup_error=False):
        self.events.clear()
        offset = log.stat().st_size
        with closing(http.client.HTTPConnection(LOOPBACK, port, timeout=4)) as conn:
            conn.set_tunnel(host, dest_port)
            try:
                conn.connect()
                conn.sock.sendall(b'probe\n')
                response = conn.sock.recv(256)
            except TimeoutError:
                raise
            except OSError:
                if expected:
                    raise
                response = b''
        evidence = log.read_bytes()[offset:].decode(errors='replace')
        if expected:
            endpoint = f'{target or host}:{dest_port}'
            self.assertEqual(response.strip(), f'{expected} {endpoint}'.encode(), evidence)
            self.assertEqual(self.events, [(expected, endpoint)])
        else:
            self.assertFalse(response, evidence)
            if lookup_error:
                self.assertIn('lookup failed', evidence)
            else:
                self.assertIn('=> reject', evidence)
            self.assertNotIn('outbound/http', evidence)
            self.assertEqual(self.events, [], evidence)

    def test_app_domain_ip_and_default(self):
        config = sample('app')
        config['inbounds'][0]['listen_port'] = 0
        config['dns']['servers'] = [{'type': 'hosts', 'tag': 'local-dns', 'path': os.devnull}]
        config['outbounds'] = self.exits
        config['log'] = {'level': 'debug'}
        local_rules(self.work, config)
        with running_listeners(BINARY, self.work, config) as (ports, log):
            for host, exit_tag in [('internal.example', 'DIRECT'), ('ad.example', None), ('work.example', 'PROXY'),
                                   ('shop.example', 'DIRECT'), ('203.0.113.9', 'DIRECT'), ('unknown.example', 'PROXY')]:
                self.probe(ports['app'], log, host, exit_tag)

    def test_rejected_candidate_preserves_active_profile_and_existing_exception(self):
        config = {'inbounds': [listener('management')], 'outbounds': self.exits,
                  'log': {'level': 'debug'},
                  'route': {'rules': [{'domain': 'keep.example', 'action': 'route', 'outbound': 'DIRECT'}],
                            'final': 'PROXY'}}
        original = json.dumps(config).encode()
        candidate = self.work / 'candidate'
        candidate.mkdir()
        with running_listeners(BINARY, self.work, config) as (ports, log):
            for attempt in ('before', 'after'):
                self.probe(ports['management'], log, 'keep.example', 'DIRECT')
                self.probe(ports['management'], log, 'other.example', 'PROXY')
                if attempt == 'before':
                    broken = json.loads(original)
                    broken['route']['rule_set'] = sample('inbound')['route']['rule_set']
                    with self.assertRaisesRegex(RuntimeError, 'private.json'):
                        with running_listeners(BINARY, candidate, broken):
                            self.fail('missing rule file accepted')
            self.assertEqual((self.work / 'config.json').read_bytes(), original)

    def clients(self, answers=None, dns_port=None):
        patch = sample('inbound')
        # The existing profile has its own listener, management policy and fallback.
        config = {'route': {'rules': [{'inbound': 'management', 'action': 'route', 'outbound': 'DIRECT'}],
                            'rule_set': [], 'final': 'PROXY'}}
        config['route']['rules'][:0] = patch['route']['rules']
        config['route']['rule_set'].extend(patch['route']['rule_set'])
        local_rules(self.work, config)
        server = ({'type': 'udp', 'server': LOOPBACK, 'server_port': dns_port} if dns_port else
                  {'type': 'hosts', 'path': os.devnull, 'predefined': answers})
        config.update(log={'level': 'debug'}, inbounds=[listener('clients'), listener('management')],
                      outbounds=self.exits, dns={'rules': patch['dns']['rules'],
                                               'servers': [dict(server, tag='trusted-dns')]})
        return running_listeners(BINARY, self.work, config)

    def test_clients_require_both_dns_results_and_recheck_after_failure(self):
        dns = self.enterContext(socketserver.UDPServer((LOOPBACK, 0), FamilyDNS))
        thread = threading.Thread(target=dns.serve_forever, args=(0.02,), daemon=True)
        thread.start()
        self.addCleanup(thread.join, 1)
        self.addCleanup(dns.shutdown)
        v4, v6 = ('198.51.100.45',), ('2001:db8::99',)
        # Test all 16 combinations without restarting the resolver or the core.
        cases = [(a, aaaa, (a, aaaa) in ((v4, v6), (v4, ()), ((), v6)))
                 for a, aaaa in product((v4, (), None, 'timeout'), (v6, (), None, 'timeout'))]
        cases += [
            (v4 + ('10.0.0.8',), v6, False), (v4, v6 + ('::1',), False),
            (('192.0.2.10',), v6, False), (v4, ('2001:db8::10',), False),
            (('169.254.169.254',), (), False), ((), ('fd00:ec2::254',), False),
            (v4, v6, True),
        ]
        with self.clients(dns_port=dns.server_address[1]) as (ports, log):
            for a, aaaa, allowed in cases:
                dns.answers = {1: a, 28: aaaa}
                for name, tag, target in [('shop.example', 'DIRECT', '203.0.113.12'),
                                          ('work.example', 'PROXY', '203.0.113.11')]:
                    with self.subTest(a=a, aaaa=aaaa, name=name):
                        dns.queries = []
                        self.probe(ports['clients'], log, name, tag if allowed else None, target,
                                   lookup_error=a in (None, 'timeout') and aaaa in (None, 'timeout'))
                        self.assertEqual(set(dns.queries), {(name, 1), (name, 28)})
            dns.queries = []
            self.probe(ports['clients'], log, 'admin.example')
            self.probe(ports['management'], log, '192.0.2.10', 'DIRECT', dest_port=22)
            self.assertFalse(dns.queries)

    def test_clients_separate_from_management_and_private(self):
        answers = {'shop.example': ['203.0.113.12'], 'work.example': ['203.0.113.11']}
        with self.clients(answers) as (ports, log):
            peer = ports['clients']
            self.probe(peer, log, 'shop.example', 'DIRECT', '203.0.113.12')
            self.probe(peer, log, 'work.example', 'PROXY', '203.0.113.11')
            self.probe(ports['management'], log, '192.0.2.10', 'DIRECT', dest_port=22)
            for dest in ('localhost', 'admin.example', 'metadata.google.internal', 'internal.example', 'ad.example',
                         'unknown.example', 'other.example', '127.0.0.1', '10.0.0.3', '172.16.0.2', '192.168.0.2',
                         '169.254.1.1', '169.254.169.254', '100.100.100.200', '192.0.2.10',
                         '[::1]', '[fe80::5]', '[fd00::1]', '[fd00:ec2::254]', '[2001:db8::10]',
                         '[::ffff:169.254.169.254]', '203.0.113.12'):
                with self.subTest(dest=dest):
                    self.probe(peer, log, dest)
            for dest_port in (22, 53, 853, 8443, 9000):
                self.probe(peer, log, 'work.example', dest_port=dest_port)

    def test_mixed_private_and_public_answers_denied_for_both_paths(self):
        for v4, v6 in [('10.0.0.8', 'fd00:ec2::254'), ('169.254.169.254', 'fe80::7'),
                       ('127.0.0.1', '::1'), ('192.0.2.10', '2001:db8::10')]:
            with self.subTest(v4=v4, v6=v6), self.clients({
                    'shop.example': ['203.0.113.12', v4],
                    'work.example': [v6, '203.0.113.11']}) as (ports, log):
                for host in ('shop.example', 'work.example'):
                    self.probe(ports['clients'], log, host)


def destination(name):
    return bytes((3, len(name))) + name.encode() + b'\x01\xbb'


def bound(port):
    return b'\x01\x7f\x00\x00\x01' + port.to_bytes(2, 'big')


class SocksMarker(socketserver.StreamRequestHandler):
    """Minimal SOCKS5 test peer. Terminate CONNECT and UDP ASSOCIATE here, never relay."""
    timeout = 3

    def handle(self):
        if self.rfile.read(3) != b'\x05\x01\x00':
            return
        self.wfile.write(b'\x05\x00')
        header = self.rfile.read(4)
        if len(header) != 4:
            return
        size = {1: 4, 4: 16}.get(header[3])
        target = self.rfile.read(size + 2) if size else self.rfile.read(self.rfile.read(1)[0] + 2)
        tag = self.server.tag
        self.server.requests.append((tag, header[1]))
        if self.server.down or (header[1] == 3 and not self.server.udp):
            self.server.refusals.append(header[1])
            if not self.server.down:
                self.wfile.write(b'\x05\x07\x00' + bound(0))  # Unsupported UDP ASSOCIATE
            # Otherwise drop the upstream connection without a SOCKS response.
            return
        if header[1] == 1:
            self.server.events.append((tag, 'tcp', target[:-2]))
            self.wfile.write(b'\x05\x00\x00' + bound(1))
            if self.rfile.read(1) == b'?':
                self.wfile.write(tag.encode())
        elif header[1] == 3:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
                udp.bind((LOOPBACK, 0))
                self.wfile.write(b'\x05\x00\x00' + bound(udp.getsockname()[1]))
                while not self.server.stopped.is_set():
                    ready, _, _ = select.select([udp, self.connection], [], [], 0.05)
                    if self.connection in ready:
                        return
                    if udp not in ready:
                        continue
                    packet, sender = udp.recvfrom(512)
                    end = 5 + packet[4]
                    host, token = packet[5:end], packet[end + 2:]
                    self.server.events.append((tag, 'udp', host, packet[end:end + 2], token))
                    udp.sendto(packet[:end + 2] + tag.encode() + b'|' + token, sender)


class ReusablePeer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True

    def shutdown(self):
        self.stopped.set()
        super().shutdown()


@unittest.skipUnless(BINARY, 'set AGENTROUTE_TEST_SING_BOX for isolated native tests')
class FixedExitTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.events = []
        self.config = sample('egress')
        self.config.update(inbounds=[listener('jobs', 'socks')], log={'level': 'debug'})
        self.config['route']['final'] = 'DIRECT'
        for tag in ('backup', 'DIRECT'):
            self.config['outbounds'].append({'type': 'socks', 'tag': tag, 'server': LOOPBACK, 'version': '5'})
        self.requests = []
        self.peers = {}
        for item in self.config['outbounds']:
            self.assertEqual((item['type'], item['server']), ('socks', LOOPBACK))
            peer = self.start_peer(item['tag'])
            item['server_port'] = peer.server_address[1]
        self.primary = self.peers['billing-exit']

    def start_peer(self, tag, port=0):
        server = self.enterContext(ReusablePeer((LOOPBACK, port), SocksMarker))
        server.stopped = threading.Event()
        server.tag, server.events, server.requests = tag, self.events, self.requests
        server.down, server.udp, server.refusals = False, True, []
        thread = threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True)
        thread.start()
        self.addCleanup(thread.join, 1)
        self.addCleanup(server.shutdown)
        self.peers[tag] = server
        return server

    @contextmanager
    def session(self, port, tcp_name=None):
        with socket.create_connection((LOOPBACK, port), timeout=2) as conn, conn.makefile('rb') as reader:
            conn.sendall(b'\x05\x01\x00')
            self.assertEqual(reader.read(2), b'\x05\x00')
            conn.sendall(b'\x05\x01\x00' + destination(tcp_name) if tcp_name else b'\x05\x03\x00' + bound(0))
            header = reader.read(4)
            if header[:2] != b'\x05\x00':
                raise ConnectionRefusedError('SOCKS refused')
            self.assertEqual(header[3], 1)
            addr = socket.inet_ntoa(reader.read(4))
            relay = int.from_bytes(reader.read(2), 'big')
            if tcp_name:
                yield conn
            else:
                self.assertEqual(addr, LOOPBACK)
                with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
                    udp.settimeout(0.2)
                    udp.connect((addr, relay))
                    yield udp

    def send(self, port, name, protocol):
        with self.session(port, name if protocol == 'tcp' else None) as conn:
            conn.sendall((b'\0\0\0' + destination(name) if protocol == 'udp' else b'') + b'?')
            return conn.recv(512)

    def check_path(self, ports, log, name, protocol, tag=None, reason=None):
        offset = log.stat().st_size
        before = len(self.events)
        try:
            reply = self.send(ports['jobs'], name, protocol)
        except OSError:
            if tag:
                raise
            reply = b''
        trace = log.read_bytes()[offset:].decode(errors='replace')
        deadline = time.monotonic() + 1
        while reason and reason not in trace and time.monotonic() < deadline:
            time.sleep(0.01)
            trace = log.read_bytes()[offset:].decode(errors='replace')
        if tag:
            self.assertTrue(reply.endswith(tag.encode()), trace)
            self.assertEqual(self.events[before:], [(tag, protocol, name.encode())], trace)
        else:
            self.assertFalse(reply, trace)
            self.assertIn(reason, trace)
            self.assertIn(name, trace)
            self.assertNotIn('outbound/socks[DIRECT]', trace)
            self.assertNotIn('outbound/socks[backup]', trace)
            self.assertEqual(self.events[before:], [], trace)

    def test_external_udp_is_rejected_before_dns_or_egress(self):
        config = sample('inbound')
        local_rules(self.work, config)
        config.update(inbounds=[listener('clients', 'socks')], log={'level': 'debug'},
                      dns=dict(config['dns'], servers=[
                          {'tag': 'trusted-dns', 'type': 'hosts', 'path': os.devnull}]),
                      outbounds=self.config['outbounds'][-2:])
        config['outbounds'][0]['tag'] = 'PROXY'
        with running_listeners(BINARY, self.work, config) as (ports, log):
            self.check_path({'jobs': ports['clients']}, log, 'shop.example', 'udp', reason='=> reject')

    def test_shared_association_rejects_every_order_even_across_port_restart(self):
        with running_listeners(BINARY, self.work, self.config) as (ports, log):
            restored = []
            for first, middle, last in permutations(('billing', 'build', 'other')):
                second = middle if middle != 'other' else last
                restored.append(second + '-exit')
                peer = self.peers[second + '-exit']
                port = peer.server_address[1]
                with self.subTest(first=first, middle=middle), self.session(ports['jobs']) as udp:
                    pair = (udp.getsockname(), udp.getpeername())
                    for phase, service in [('start', first), ('middle', middle), ('last', last),
                                           ('drop', second), ('closed', second), ('restored', second),
                                           ('same', first)]:
                        if phase == 'drop':
                            peer.down = True
                        if phase == 'closed':
                            peer.shutdown()
                            peer.server_close()
                        if phase == 'restored':
                            self.start_peer(peer.tag, port)
                        before = len(self.events), len(self.requests)
                        offset = log.stat().st_size
                        packet = b'\0\0\0' + destination(service + '.example') + os.urandom(6)
                        self.assertEqual(udp.send(packet), len(packet))
                        with self.assertRaises((TimeoutError, ConnectionRefusedError)):
                            udp.recv(512)
                        self.assertEqual((udp.getsockname(), udp.getpeername()), pair)
                        self.assertEqual((len(self.events), len(self.requests)), before)
                        trace = log.read_bytes()[offset:].decode(errors='replace')
                        if phase == 'start':
                            self.assertIn('=> reject', trace)
                        self.assertNotIn('outbound/socks', trace)
                        if phase in ('closed', 'restored'):
                            self.check_path(ports, log, second + '.example', 'tcp',
                                            tag=peer.tag if phase == 'restored' else None,
                                            reason='connection refused' if phase == 'closed' else None)
        self.assertEqual([tag for tag, cmd in self.requests if cmd == 1], restored)
        self.assertFalse([cmd for _, cmd in self.requests if cmd == 3])

    def add_fixed_udp(self):
        patch = sample('fixed-udp')
        for entry in patch['inbounds']:
            self.assertEqual((entry['type'], entry['network'], entry['listen']), ('direct', 'udp', LOOPBACK))
            entry['listen_port'] = 0
        self.config['inbounds'].extend(patch['inbounds'])
        self.config['route']['rules'][:0] = patch['route']['rules']

    def fixed_packet(self, udp, log, service, reason=None, existing=False):
        # Keep the same client socket. Only the destination port selects a business.
        tag = service + '-exit'
        port = re.search(r'inbound/direct\[' + service + r'-udp\]: udp server started at 127\.0\.0\.1:(\d+)',
                         log.read_text())
        self.assertIsNotNone(port)
        endpoint = (LOOPBACK, int(port[1]))
        token = os.urandom(6)
        before, req, offset = len(self.events), len(self.requests), log.stat().st_size
        udp.sendto(token, endpoint)
        if reason:
            with self.assertRaises(TimeoutError):
                udp.recvfrom(512)
            trace = log.read_bytes()[offset:].decode(errors='replace')
            if not existing:
                self.assertIn('=> route(' + tag + ')', trace)
            self.assertIn(reason, trace)
            self.assertEqual(self.events[before:], [])
        else:
            self.assertEqual(udp.recvfrom(512), (tag.encode() + b'|' + token, endpoint))
            self.assertEqual(self.events[before:], [(tag, 'udp', (service + '.example').encode(), b'\x01\xbb', token)])
        self.assertTrue(all(request == (tag, 3) for request in self.requests[req:]))

    def test_fixed_udp_reuses_sender_in_both_directions(self):
        self.add_fixed_udp()
        with running_listeners(BINARY, self.work, self.config) as (_, log):
            for order in [('billing', 'build'), ('build', 'billing')]:
                with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
                    udp.bind((LOOPBACK, 0))
                    udp.settimeout(1)
                    for service in order * 3:
                        self.fixed_packet(udp, log, service)
        self.assertEqual(len(self.events), 12)
        self.assertEqual(len(self.requests), 4)

    def test_fixed_udp_other_path_survives_peer_port_close_and_reopen(self):
        self.add_fixed_udp()
        with running_listeners(BINARY, self.work, self.config) as (_, log):
            for live, down in [('billing', 'build'), ('build', 'billing')]:
                with self.subTest(down=down), socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
                    udp.bind((LOOPBACK, 0))
                    udp.settimeout(0.5)
                    self.fixed_packet(udp, log, live)
                    self.fixed_packet(udp, log, down)
                    peer = self.peers[down + '-exit']
                    peer.shutdown()
                    peer.server_close()
                    self.fixed_packet(udp, log, down, 'connection refused', existing=True)
                    self.fixed_packet(udp, log, down, 'connection refused')
                    self.fixed_packet(udp, log, live)
                    self.start_peer(peer.tag, peer.server_address[1])
                    self.fixed_packet(udp, log, down)
                    self.fixed_packet(udp, log, live)
        self.assertEqual(len(self.events), 10)
        self.assertNotIn('DIRECT', [tag for tag, _ in self.requests])
        self.assertNotIn('backup', [tag for tag, _ in self.requests])

    def test_tcp_udp_counts_outage_no_fallback_and_restart(self):
        original = json.dumps(self.config)
        for phase in ('normal', 'outage', 'unsupported', 'tcp-only', 'restored'):
            self.primary.udp = phase != 'unsupported'
            self.primary.down = phase == 'outage'
            self.config = json.loads(original)
            if phase != 'tcp-only':
                self.add_fixed_udp()
            with self.subTest(phase=phase), running_listeners(BINARY, self.work, self.config) as (ports, log):
                with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
                    udp.settimeout(0.4)
                    for service in ('billing', 'build'):
                        name = service + '.example'
                        broken = service == 'billing' and phase == 'outage'
                        self.check_path(ports, log, name, 'tcp', tag=None if broken else service + '-exit',
                                        reason='=> route(billing-exit)' if broken else None)
                        self.check_path(ports, log, name, 'udp', reason='=> reject')
                        if phase != 'tcp-only':
                            refused = broken or service == 'billing' and phase == 'unsupported'
                            self.fixed_packet(udp, log, service, 'billing-exit' if refused else None)
                    for protocol in ('tcp', 'udp'):
                        self.check_path(ports, log, 'unknown.example', protocol, reason='=> reject')
        self.assertEqual(self.primary.refusals, [1, 3, 3])  # CONNECT, UDP ASSOCIATE
        counts = {item['tag']: sum(tag == item['tag'] for tag, *_ in self.events)
                  for item in self.config['outbounds']}
        self.assertEqual(counts, {'billing-exit': 6, 'build-exit': 9, 'backup': 0, 'DIRECT': 0})
        self.assertNotIn('DIRECT', [tag for tag, _ in self.requests])
        self.assertNotIn('backup', [tag for tag, _ in self.requests])
