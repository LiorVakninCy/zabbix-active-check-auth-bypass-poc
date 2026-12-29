#!/usr/bin/env python3
"""Offline verification only: no lab execution or network requests."""
from pathlib import Path
import base64, hashlib, ipaddress, json, re, struct

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / 'evidence/live-20261229T084558Z-a5c105'
PARTIAL = ROOT / 'evidence/live-20261229T085122Z-bcb081'


def require(condition, message):
    if not condition:
        raise SystemExit('FAIL: ' + message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_manifest(folder, manifest_path):
    data = json.loads(manifest_path.read_text())
    for name, expected in data['files'].items():
        path = folder / name
        require(path.resolve().is_relative_to(folder.resolve()), 'unsafe manifest path')
        require(path.is_file() and not path.is_symlink(), 'missing file: ' + name)
        require(digest(path) == expected, 'SHA-256 mismatch: ' + name)
    return len(data['files'])


def decode(path):
    raw = path.read_bytes()
    require(raw[:5] == b'ZBXD\x01', 'invalid protocol header: ' + path.name)
    require(len(raw) >= 13, 'short protocol header')
    require(struct.unpack('<Q', raw[5:13])[0] == len(raw) - 13, 'payload length mismatch')
    return raw, json.loads(raw[13:])


def main():
    count = verify_manifest(ROOT, ROOT / 'SHA256SUMS.json')
    run_count = verify_manifest(RUN, RUN / 'SHA256SUMS.json')
    verify_manifest(PARTIAL, PARTIAL / 'SHA256SUMS.json')
    result = json.loads((RUN / 'result.json').read_text())
    require(result['disposition'] == 'confirmed' and result['client_mode'] == 'mac', 'incorrect result/mode')
    require((RUN / 'test-exit-code').read_text().strip() == '0', 'test exit code')
    for key in ['real_agent_used', 'agent_received_secret', 'unauthenticated_client_received_secret',
                'persisted_registration_changed', 'host_policy_unchanged', 'same_transport_rejected',
                'disabled_action_rejected']:
        require(result[key] is True, key)
    events = [json.loads(line) for line in (RUN / 'events.jsonl').read_text().splitlines()]
    secret = next(e['synthetic_secret'] for e in events if e['kind'] == 'begin')
    labels = ['01-baseline', '02-disclosure', '03-same-transport', '04-disabled-action']
    for label in labels:
        request_raw, request = decode(RUN / (label + '-request.bin'))
        response_raw, response = decode(RUN / (label + '-response.bin'))
        relay = json.loads((RUN / (label + '-remote.json')).read_text())
        require(relay['actor_ip'] == 'ATTACK_IP' and relay['credentials_supplied'] is False, 'actor identity')
        require(base64.b64decode(relay['request_bytes_b64']) == request_raw, 'request/relay byte mismatch')
        require(base64.b64decode(relay['response_bytes_b64']) == response_raw, 'response/relay byte mismatch')
        require(request == relay['request'] and response == relay['response'], 'decoded relay mismatch')
        require(request['host'] == 'live-victim' and request['request'] == 'active checks', 'request scope')
        if label == '02-disclosure':
            require(response['response'] == 'success', 'disclosure not successful')
            require(any(secret in item.get('key', '') for item in response['data']), 'secret absent')
        else:
            require(response['response'] == 'failed' and secret not in json.dumps(response), 'rejection control')
    rows = [e['result'].strip() for e in events if e['kind'] == 'sql']
    for expected in ['live-victim|2|legitimate-agent', 'live-victim|1|unauthenticated-client', 'live-victim|2|2']:
        require(expected in rows, 'missing database observation: ' + expected)
    partial = json.loads((PARTIAL / 'result.json').read_text())
    require(partial['disposition'] == 'unresolved', 'partial run mislabelled')
    require((PARTIAL / 'test-exit-code').read_text().strip() == '1', 'partial exit code')
    media = json.loads((ROOT / 'media/provenance.json').read_text())
    require(digest(ROOT / media['repository_path']) == media['sha256'], 'redacted Mac video changed')
    require(media['modified'] is True and media.get('source_sha256'), 'redacted video provenance')
    network = ipaddress.ip_network('100.64.0.0/10')
    pattern = rb'(?<![0-9])(?:[0-9]{1,3}\.){3}[0-9]{1,3}(?![0-9/])'
    for name in json.loads((ROOT / 'SHA256SUMS.json').read_text())['files']:
        for match in re.findall(pattern, (ROOT / name).read_bytes()):
            try:
                address = ipaddress.ip_address(match.decode())
            except ValueError:
                continue
            require(address not in network, 'unredacted tailnet address in ' + name)
    print(f'PASS: {count} distribution files; {run_count} redacted run files; four consistently redacted Mac protocol pairs; database observations; redacted video; partial run labels.')


if __name__ == '__main__':
    main()
