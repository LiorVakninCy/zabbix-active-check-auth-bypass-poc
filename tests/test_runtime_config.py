"""Offline guard checks. These tests never contact a Zabbix instance."""
import contextlib
import importlib.util
import io
import ipaddress
import os
from pathlib import Path
import socket
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]

def load(name):
    spec = importlib.util.spec_from_file_location('test_' + name, ROOT / 'lab' / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class RuntimeConfigurationTests(unittest.TestCase):
    def test_missing_target_fails_before_network(self):
        client = load('mac_client')
        with patch.dict(os.environ, {}, clear=True), patch.object(sys, 'argv', ['mac_client.py']), \
             patch.object(socket, 'create_connection') as connect, contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as error:
                client.main()
            self.assertEqual(error.exception.code, 2)
            connect.assert_not_called()

    def test_wrong_mac_source_fails_before_controller_login(self):
        client = load('mac_client')
        network = ipaddress.ip_network('100.64.0.0/10')
        configured, target, actual = map(str, [network[1], network[2], network[3]])
        with patch.dict(os.environ, {'ATTACK_IP': configured, 'TARGET_IP': target}, clear=True), \
             patch.object(sys, 'argv', ['mac_client.py']), \
             patch.object(socket, 'create_connection') as connect, patch.object(client, 'Lab') as lab, \
             contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            connect.return_value.__enter__.return_value.getsockname.return_value = (actual, 12345)
            with self.assertRaises(SystemExit):
                client.main()
            lab.assert_not_called()
            self.assertEqual(connect.call_args.args[0], (target, 18765))

    def test_plaintext_guard_rejects_source_change_before_sending(self):
        client = load('mac_client')
        with tempfile.TemporaryDirectory() as tmp, patch.object(socket, 'create_connection') as connect:
            sock = connect.return_value.__enter__.return_value
            sock.getsockname.return_value = ('changed-source', 12345)
            with self.assertRaises(AssertionError):
                client.send_plaintext('unused-target', 19051, {'host':'live-victim','metadata':'baseline-control','label':'01-baseline'}, 'expected-source', Path(tmp))
            sock.sendall.assert_not_called()

    def test_relay_requires_configured_source(self):
        with patch.dict(os.environ, {}, clear=True):
            relay = load('mac_relay')
            with self.assertRaisesRegex(ValueError, 'Set ATTACK_IP'):
                relay.start_relay('unused', Path('.'), Path('.'), 'unused')

    def test_relay_rejects_non_tailnet_source(self):
        address = str(ipaddress.ip_address(0xCB007101))
        with patch.dict(os.environ, {'ATTACK_IP':address}, clear=True):
            relay = load('mac_relay')
            with self.assertRaisesRegex(ValueError, 'loopback or Tailscale'):
                relay.start_relay('unused', Path('.'), Path('.'), 'unused')


if __name__ == '__main__':
    unittest.main()
