"""Exercise noVNC renewal decisions with stubbed Docker (no daemon or network)."""

from pathlib import Path
import re
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = (ROOT / 'scripts/sync-beyondcompare-certs.sh').read_text()


def function(name):
    return re.search(rf'(?m)^{name}\(\) \{{\n(?s:.*?)^\}}$', SCRIPT)[0]


def bash(source, *args):
    return subprocess.run(['bash', '-c', 'set -euo pipefail\n' + source, 'test', *args],
                          capture_output=True, text=True, timeout=10)


class NoVNCReloadTests(unittest.TestCase):
    def test_preflight_before_reload_and_no_reload_on_config_error(self):
        fixture = '''
            timeout() { shift; "$@"; }
            docker() {
                [[ $1 == exec && $2 == fixture && $3 == /opt/base/sbin/nginx ]] || return 2
                [[ $4 == -c && $5 == /opt/base/etc/nginx/nginx.conf && $6 == -g && $7 == 'daemon off;' ]] || return 2
                shift 7
                printf '%s\\n' "$*"
                if [[ $1 == -t && $valid == no ]]; then return 1; fi
            }
            valid=$1
            reload_novnc_nginx fixture
        '''
        for valid, expected, commands in [('yes', 0, ['-t', '-s reload']), ('no', 1, ['-t'])]:
            with self.subTest(valid=valid):
                test = bash(function('reload_novnc_nginx') + '\n' + fixture, valid)
                self.assertEqual(test.returncode, expected, test.stderr)
                self.assertEqual(test.stdout.splitlines(), commands)

    def test_fingerprint_uses_case_normalized_digest_only(self):
        fixture = '''
            openssl() { printf '%s\\n' "$line"; }
            line=$1
            leaf_fingerprint
        '''
        fp = ':'.join(['ab'] * 32)
        for label in ('sha256 Fingerprint', 'SHA2-256 Fingerprint'):
            with self.subTest(label=label):
                test = bash(function('leaf_fingerprint') + '\n' + fixture, f'{label}={fp}')
                self.assertEqual(test.returncode, 0, test.stderr)
                self.assertEqual(test.stdout.strip(), fp.upper())
        test = bash(function('leaf_fingerprint') + '\n' + fixture, 'sha256 Fingerprint=ab:cd')
        self.assertNotEqual(test.returncode, 0)

    def test_live_probe_rejects_client_failure_even_if_a_leaf_was_printed(self):
        fixture = '''
            timeout() { shift; "$@"; }
            docker() { printf 'certificate-like output\\n'; return "$rc"; }
            leaf_fingerprint() { local got; IFS= read -r got; [[ $got == 'certificate-like output' ]]; echo LEAF; }
            TLS_HOSTNAME=localhost
            rc=$1
            served_fingerprint fixture 5800
        '''
        for status in ('0', '1'):
            with self.subTest(status=status):
                test = bash(function('served_fingerprint') + '\n' + fixture, status)
                self.assertEqual(test.returncode == 0, status == '0', test.stderr)
                self.assertEqual(test.stdout.strip(), 'LEAF' if status == '0' else '')

    def test_stale_live_leaf_fails_and_is_reported(self):
        fixture = """
            served_fingerprint() { printf 'OLD\\n'; }
            wait_for_cert fixture 5800 NEW 0
        """
        test = bash(function('wait_for_cert') + '\n' + fixture)
        self.assertNotEqual(test.returncode, 0)
        self.assertIn('Expected live leaf: NEW', test.stderr)
        self.assertIn('Last observed live leaf: OLD', test.stderr)

    def test_sync_requires_verified_live_leaf_and_expected_mount(self):
        fixture = '''
            sync_pair() { echo previous-fixture; }
            notify_unraid() { printf 'NOTICE %s %s\\n' "$1" "$2"; }
            served_fingerprint() { echo "$before"; }
            timeout() { shift; "$@"; }
            docker() {
                [[ $* == 'exec fixture cat /config/certs/web-fullchain.pem' ]] || return 2
                echo "$mounted"
            }
            leaf_fingerprint() { local input; IFS= read -r input; printf '%s\\n' "$input"; }
            reload_novnc_nginx() { echo RELOAD; return "$reload_status"; }
            wait_for_cert() { echo VERIFY; [[ $after == "$3" ]]; }
            snapshot=$PWD
            running=fixture
            expected=NEW
            NOVNC_RELOAD_WAIT=0
            before=$1 mounted=$2 after=$3 NOVNC_RELOAD_MODE=$4 reload_status=$5
            sync_target fixture 5800 "$PWD" 1000 1000
        '''
        scenarios = [
            (('NEW', 'NEW', 'NEW', 'graceful', '0'), True, False, False),
            (('OLD', 'OLD', 'NEW', 'graceful', '0'), False, False, False),
            (('OLD', 'NEW', 'NEW', 'graceful', '0'), True, True, True),
            (('OLD', 'NEW', 'OLD', 'graceful', '0'), False, True, True),
            (('OLD', 'NEW', 'NEW', 'graceful', '1'), True, True, True),
            (('OLD', 'NEW', 'NEW', 'monitor', '0'), True, False, True),
        ]
        for args, ok, reload, verify in scenarios:
            with self.subTest(args=args):
                test = bash(function('sync_target') + '\n' + fixture, *args)
                self.assertEqual(test.returncode == 0, ok, test.stderr)
                actions = test.stdout.splitlines()
                self.assertEqual('RELOAD' in actions, reload, test.stdout)
                self.assertEqual('VERIFY' in actions, verify, test.stdout)
                if not ok:
                    self.assertNotIn('NOTICE normal TLS certificate verified', actions)


if __name__ == '__main__':
    unittest.main()
