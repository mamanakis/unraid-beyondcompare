"""Regression tests for the Selkies smoke-test exception (no Docker or network)."""

import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    'tls_alert', ROOT / '.github/ci/check-plain-http-tls-alert.py'
)
tls_alert = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(tls_alert)
ALERT = bytes.fromhex('15 03 03 00 02 02 32')  # TLS alert, fatal decode_error.


class SelkiesPlainHTTPTests(unittest.TestCase):
    def test_only_a_complete_fatal_alert_is_accepted(self):
        self.assertTrue(tls_alert.is_fatal_alert(ALERT))
        for reply in (
            b'', ALERT[:-1], ALERT + b'\n', b'HTTP/1.', b'<html>!',
            bytes.fromhex('17 03 03 00 02 02 32'),  # Application data, not an alert.
            bytes.fromhex('15 03 03 00 02 01 00'),  # Warning close_notify.
        ):
            with self.subTest(reply=reply):
                self.assertFalse(tls_alert.is_fatal_alert(reply))

    def test_probe_reads_fragmented_alert_on_loopback(self):
        with patch.object(tls_alert.socket, 'create_connection') as connect:
            sock = connect.return_value.__enter__.return_value
            sock.recv.side_effect = [ALERT[:3], ALERT[3:], b'']
            self.assertEqual(tls_alert.probe(12345), ALERT)
            connect.assert_called_once_with(('127.0.0.1', 12345), timeout=5)
            self.assertIn(b'GET / HTTP/1.1\r\n', sock.sendall.call_args.args[0])
            self.assertNotIn(b'Authorization:', sock.sendall.call_args.args[0])

    def test_probe_bounds_data_and_rejects_trailing_bytes(self):
        with patch.object(tls_alert.socket, 'create_connection') as connect:
            sock = connect.return_value.__enter__.return_value
            sock.recv.side_effect = [ALERT, b'<']
            self.assertFalse(tls_alert.is_fatal_alert(tls_alert.probe(12345)))
            self.assertEqual([c.args for c in sock.recv.call_args_list], [(8,), (1,)])

    def test_reset_after_full_alert_does_not_discard_it(self):
        with patch.object(tls_alert.socket, 'create_connection') as connect:
            sock = connect.return_value.__enter__.return_value
            sock.recv.side_effect = [ALERT, ConnectionResetError()]
            self.assertEqual(tls_alert.probe(12345), ALERT)


if __name__ == '__main__':
    unittest.main()
