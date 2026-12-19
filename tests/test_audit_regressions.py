"""Offline regression tests: no Docker, GitHub, registry, or external network calls."""
import copy
import datetime as dt
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
CI = ROOT / '.github/ci'
sys.path.insert(0, str(CI))
import lockfile as lock

spec = importlib.util.spec_from_file_location('prune_ghcr', CI / 'prune-ghcr.py')
prune = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prune)


def shell(script, *args, env=None, cwd=ROOT):
    return subprocess.run(['bash', '-c', script, 'fixture', *map(str, args)], cwd=cwd,
                          env=env, text=True, capture_output=True, check=False)


class LockTests(unittest.TestCase):
    def setUp(self):
        self.doc = json.loads((ROOT / 'build-lock.json').read_text())
        # Tests work both before and after the production lockfile is bootstrapped.
        self.doc['bootstrapped'] = False
        self.doc['bcompare'] = dict(version='', deb_sha256='')
        for pin in self.doc['variants'].values():
            pin['base_digest'] = ''

    def test_bootstrap_validates_every_field(self):
        self.assertEqual(lock.validate(self.doc), self.doc)
        for malformed in ('null', '', 'ubuntu@@tag'):
            mutant = copy.deepcopy(self.doc)
            mutant['variants']['novnc']['base_image'] = malformed
            with self.assertRaises(ValueError):
                lock.validate(mutant)
        for key, value in [('bootstrapped', 'false'), ('updated_at', '2026-02-31T00:00:00Z'), ('extra', 1)]:
            with self.assertRaises(ValueError):
                lock.validate({**self.doc, key: value})
        with self.assertRaises(ValueError):
            lock.unique_object([('repeat', 1), ('repeat', 2)])

    def test_candidate_rejects_bad_digest_without_mutating_input(self):
        d = 'sha256:' + '0' * 64
        good = lock.candidate(self.doc, '5.2.7-32913', 'f' * 64, d, d)
        self.assertTrue(good['bootstrapped'])
        with self.assertRaises(ValueError):
            lock.candidate(self.doc, '5.2.7-32913', 'f' * 64, d, 'null')
        self.assertFalse(self.doc['bootstrapped'])
        self.assertEqual(self.doc['bcompare']['version'], '')

    def test_bc4_lock_can_be_migrated_but_not_used_to_build(self):
        digest = 'sha256:' + '0' * 64
        legacy = lock.candidate(self.doc, '5.2.7-32913', 'a' * 64, digest, digest)
        legacy['bcompare']['version'] = '4.4.7-28397'
        self.assertEqual(lock.validate(legacy), legacy)
        with self.assertRaisesRegex(ValueError, 'expected a Beyond Compare 5 package'):
            lock.candidate(legacy, '4.4.7-28397', 'a' * 64, digest, digest)
        for variant in lock.VARIANTS:
            with self.subTest(variant=variant):
                with self.assertRaisesRegex(ValueError, 'expected a Beyond Compare 5 package'):
                    lock.build_fields(legacy, variant)
        fresh = lock.candidate(legacy, '5.2.8-33052', 'b' * 64, digest, digest)
        self.assertEqual(fresh['bcompare'], {'version': '5.2.8-33052', 'deb_sha256': 'b' * 64})
        self.assertEqual(legacy['bcompare']['version'], '4.4.7-28397')

    def test_fingerprint_is_single_line(self):
        expected = (ROOT / lock.ANCHOR).read_bytes().rstrip(b'\n')
        with tempfile.TemporaryDirectory() as temp:
            original = lock.ANCHOR
            try:
                lock.ANCHOR = Path(temp, 'fingerprint')
                for raw, valid in [(expected + b'\n', True), (expected, True),
                                   (expected + b'\n\n', False), (expected.lower(), False),
                                   (expected + b'\r\n', False)]:
                    lock.ANCHOR.write_bytes(raw)
                    if valid:
                        self.assertEqual(lock.fingerprint(), expected.decode())
                    else:
                        with self.assertRaises(ValueError):
                            lock.fingerprint()
            finally:
                lock.ANCHOR = original

    def test_release_input_key_changes_when_checksum_does(self):
        # Subprocess is inert: isolate the manifest contribution from repository setup.
        with patch.object(lock.subprocess, 'check_output', return_value=b'tree'):
            self.assertNotEqual(lock.content_key({'bc_deb_sha256': '1' * 64}, 'kasmvnc'),
                                lock.content_key({'bc_deb_sha256': '2' * 64}, 'kasmvnc'))


class PackageTests(unittest.TestCase):
    def test_both_dockerfiles_fail_closed_before_installing(self):
        # Execute only the package-layer control flow against non-destructive commands.
        fake_package = b'fixture archive\n'
        expected = hashlib.sha256(fake_package).hexdigest()
        fixture = r'''
            mktemp() { printf '%s\n' "$FIXTURE"; }
            apt-get() {
                case $1 in
                    download) printf 'fixture archive\n' > ./bcompare_fixture.deb ;;
                    install) echo 'package-install-called' ;;
                esac
            }
            mv() { :; }
            mkdir() { :; }
            touch() { :; }
            rm() { :; }
        '''
        for variant in lock.VARIANTS:
            text = (ROOT / variant / 'Dockerfile').read_text()
            # Only the RUN that contains the exact package digest check.
            logical = re.sub(r'\\\n[ \t]*', ' ', text)
            block = next(line[4:] for line in logical.splitlines() if line.startswith('RUN ') and 'sha256sum -c' in line)
            for name, version, sha, success in [('match', '5.2.7-32913', expected, True),
                                                ('mismatch', '5.2.7-32913', '0' * 64, False),
                                                ('version only', '5.2.7-32913', '', False),
                                                ('checksum only', '', expected, False)]:
                with self.subTest(variant=variant, name=name), tempfile.TemporaryDirectory() as temp:
                    result = shell(fixture + '\n' + block, cwd=temp,
                                   env=dict(os.environ, FIXTURE=temp, BC_VERSION=version, BC_DEB_SHA256=sha))
                    self.assertEqual(result.returncode == 0, success, result.stderr)
                    self.assertEqual('package-install-called' in result.stdout, success, result.stderr)


class RegistryTests(unittest.TestCase):
    def test_authorization_is_not_a_missing_manifest(self):
        for output, expected in [('manifest unknown', 3), ('unauthorized', 1),
                                 ('404 not found', 1), ('manifest unknown: unauthorized', 1)]:
            with self.subTest(output=output):
                result = shell('source "$1"; fixture_error=$2; skopeo() { printf "%s\\n" "$fixture_error" >&2; return 1; }; registry_digest ghcr.io/fixture/name:tag', CI / 'registry.sh', output)
                self.assertEqual(result.returncode, expected, result.stderr)

    def test_existing_rollback_tag_is_not_overwritten(self):
        script = '''source "$1"; registry_digest() { echo sha256:existing; }; copy_digest() { echo copy-called; }; immutable_copy source destination sha256:new'''
        result = shell(script, CI / 'registry.sh')
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn('copy-called', result.stdout)


class RetentionTests(unittest.TestCase):
    def test_distinct_versions_active_aliases_and_age(self):
        def record(num, tags, year=2020, day=1):
            return dict(id=num, updated_at=f'{year}-01-{day:02d}T00:00:00Z', metadata={'container': {'tags': tags}})

        rows = [record(1, ['5.1-abc1234-kasmvnc'], day=1),
                record(2, ['5.2-abc1235-kasmvnc'], day=4),
                record(3, ['5.3-abc1236-kasmvnc'], day=5),
                record(4, ['5.3-abc1237-kasmvnc'], day=6),
                record(5, ['5.4-kasmvnc', 'kasmvnc']),
                record(6, ['5.4-abc1238-kasmvnc']),
                record(7, ['5.5-abc1239-kasmvnc']),
                record(8, ['candidate-12-1-novnc']),
                record(9, ['5.0-' + 'a' * 64 + '-kasmvnc', 'candidate-12-2-kasmvnc']),
                record(10, ['5.0-abc1240-kasmvnc', 'keep-me']),
                record(11, ['5.0-abc1241-novnc'], year=2026)]
        now = dt.datetime(2026, 6, 15, tzinfo=dt.timezone.utc)
        self.assertEqual({r['id'] for _, _, r in prune.candidates(rows, '5.5', now)}, {1, 9})


class VNCProbeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location('vnc_auth_check', CI / 'vnc-auth-check.py')
        cls.probe = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.probe)

    def test_unix_socket_preferred_and_legacy_tls_supported(self):
        for transport, expected in (
            ('unix', ['nc.openbsd', '-U', '/tmp/vnc.sock']),
            ('tcp', ['openssl', 's_client', '-quiet', '-connect', '127.0.0.1:5900']),
        ):
            with self.subTest(transport=transport):
                with patch.object(self.probe.subprocess, 'check_output', return_value=transport) as check:
                    _, command = self.probe.probe_command('fixture')
                self.assertIn('[ -S /tmp/vnc.sock ]', check.call_args.args[0][-1])
                self.assertEqual(command, ['docker', 'exec', '-i', 'fixture', *expected])

    def test_requires_password_auth_without_attempting_login(self):
        # Local stand-in for a server: one banner and one capability list, no sockets or auth.
        fixture = r"""
import sys
banner = b'RFB 003.008\n'
sys.stdout.buffer.write(banner)
sys.stdout.buffer.flush()
assert sys.stdin.buffer.read(len(banner)) == banner
sys.stdout.buffer.write(bytes.fromhex(sys.argv[1]))
sys.stdout.buffer.flush()
"""
        self.probe.check_security_types([sys.executable, '-c', fixture, '0102'])
        for offered in ('0101', '020201', '00'):
            with self.subTest(offered=offered), self.assertRaises(RuntimeError):
                self.probe.check_security_types([sys.executable, '-c', fixture, offered])


class TLSRegressionTests(unittest.TestCase):
    def test_leaf_validation_and_pair_rollback(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp)
            certs = p / 'certs'
            certs.mkdir()
            uid, gid = (99, 100) if os.getuid() == 0 else (os.getuid(), os.getgid())
            for variant in ('new', 'old'):
                subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '2',
                                '-subj', '/CN=smoke.local', '-addext', 'subjectAltName=DNS:smoke.local',
                                '-keyout', str(p / (variant + '.key')), '-out', str(p / (variant + '.cert'))],
                               capture_output=True, check=True)
            for suffix in ('cert', 'key'):
                (certs / f'current.{suffix}').write_bytes((p / f'old.{suffix}').read_bytes())
            source = ROOT / 'scripts/sync-beyondcompare-certs.sh'
            env = dict(os.environ, TLS_HOSTNAME='smoke.local', TLS_CA_FILE=str(p / 'new.cert'), TLS_MIN_VALIDITY='60')
            args = (source, p, uid, gid)
            valid = shell('source "$1"; validate_pair "$2/new.cert" "$2/new.key" "$2/leaf"', *args, env=env)
            self.assertEqual(valid.returncode, 0, valid.stderr)
            for change in ({'TLS_HOSTNAME': 'unexpected.local'}, {'TLS_MIN_VALIDITY': '999999'}):
                result = shell('source "$1"; validate_pair "$2/new.cert" "$2/new.key" "$2/leaf"', *args, env={**env, **change})
                self.assertNotEqual(result.returncode, 0)
            result = shell('source "$1"; validate_pair "$2/new.cert" "$2/old.key" "$2/leaf"', *args, env=env)
            self.assertNotEqual(result.returncode, 0)
            command = 'sync_pair "$2/new.cert" "$2/new.key" "$2/certs" current.cert current.key "$3" "$4"'
            migrate = command.replace('/new.', '/old.')
            result = shell('source "$1"; ' + migrate, *args, env={**env, 'TLS_CA_FILE': str(p / 'old.cert')})
            self.assertEqual(result.returncode, 0, result.stderr)
            # Fail only the shared generation pointer swap. Both public paths must still match the old pair.
            result = shell('source "$1"; mv() { [[ ${!#} != */.bc-tls-state/current ]] && command mv "$@"; }; ' + command, *args, env=env)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual((certs / 'current.key').read_bytes(), (p / 'old.key').read_bytes())
            self.assertEqual((certs / 'current.cert').read_bytes(), (p / 'old.cert').read_bytes())
            result = shell('source "$1"; ' + command, *args, env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual((certs / 'current.cert').read_bytes(), (p / 'new.cert').read_bytes())
            self.assertEqual((certs / '.bc-tls-state/previous/key.pem').read_bytes(), (p / 'old.key').read_bytes())
            result = shell('source "$1"; ' + command, *args, env=env)
            self.assertEqual(result.returncode, 3, result.stderr)


if __name__ == '__main__':
    unittest.main()
