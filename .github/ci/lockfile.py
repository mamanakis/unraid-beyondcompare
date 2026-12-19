#!/usr/bin/env python3
"""Validate the lock contract and emit build inputs without shell evaluation."""
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

LOCK = Path('build-lock.json')
ANCHOR = Path('.github/SCOOTER_GPG_FPR')
VARIANTS = ('selkies', 'novnc')
DIGEST = r'sha256:[0-9a-f]{64}'
# Also usable as an OCI tag component; fail explicitly on an upstream naming change.
VERSION = r'[0-9]+(?:\.[0-9]+)+(?:-[0-9A-Za-z]+(?:[.-][0-9A-Za-z]+)*)?'
IMAGE = r'(?:[a-z0-9][a-z0-9.-]*(?::[0-9]+)?/)?(?:[a-z0-9]+(?:[._-][a-z0-9]+)*/)*[a-z0-9]+(?:[._-][a-z0-9]+)*:[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}'


def matches(pattern, value):
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f'duplicate JSON key: {key}')
        result[key] = value
    return result


def keys(value, expected, field):
    if not isinstance(value, dict) or set(value) != set(expected):
        raise ValueError(f'{field} must contain exactly: {", ".join(expected)}')


def validate(doc):
    keys(doc, ('bootstrapped', 'updated_at', 'bcompare', 'variants'), 'lockfile')
    if type(doc['bootstrapped']) is not bool:
        raise ValueError('bootstrapped must be a boolean')
    if not matches(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z', doc['updated_at']):
        raise ValueError('updated_at must be an ISO 8601 UTC timestamp')
    dt.datetime.strptime(doc['updated_at'], '%Y-%m-%dT%H:%M:%SZ')
    keys(doc['bcompare'], ('version', 'deb_sha256'), 'bcompare')
    keys(doc['variants'], VARIANTS, 'variants')
    b = doc['bcompare']
    for field, value, pattern in [('bcompare.version', b['version'], VERSION),
                                  ('bcompare.deb_sha256', b['deb_sha256'], r'[0-9a-f]{64}')]:
        if (doc['bootstrapped'] and not matches(pattern, value)) or (not doc['bootstrapped'] and value != ''):
            raise ValueError(f'invalid {field} for bootstrapped={doc["bootstrapped"]}')
    if len(b['version']) > 55:  # room for commit, release run and variant in the OCI tag
        raise ValueError('bcompare.version is too long')
    for variant, pin in doc['variants'].items():
        keys(pin, ('base_image', 'base_digest'), variant)
        if not matches(IMAGE, pin['base_image']):
            raise ValueError(f'{variant}: expected a tagged base image reference')
        if (doc['bootstrapped'] and not matches(DIGEST, pin['base_digest'])) or (not doc['bootstrapped'] and pin['base_digest'] != ''):
            raise ValueError(f'{variant}: invalid base_digest for bootstrapped={doc["bootstrapped"]}')
    return doc


def fingerprint():
    raw = ANCHOR.read_bytes()
    if not re.fullmatch(rb'[0-9A-F]{40}\n?', raw):
        raise ValueError(f'{ANCHOR} must contain exactly one uppercase fingerprint')
    return raw.decode('ascii').rstrip('\n')


def load():
    return validate(json.loads(LOCK.read_text(encoding='utf-8'), object_pairs_hook=unique_object))


def outputs(fields):
    with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as f:
        for key, value in fields.items():
            if not matches(r'[a-z_][a-z0-9_]*', key) or any(c in value for c in '\r\n\0'):
                raise ValueError(f'unsafe workflow output: {key}')
            print(f'{key}={value}', file=f)


def require_bc5(version):
    if not matches(VERSION, version) or not version.startswith('5.'):
        raise ValueError(f'expected a Beyond Compare 5 package, got {version!r}; regenerate the pins from the signed BC5 APT index')


def candidate(doc, version, sha, selkies, novnc):
    require_bc5(version)
    doc = json.loads(json.dumps(doc))
    doc['bootstrapped'] = True
    doc['bcompare'] = {'version': version, 'deb_sha256': sha}
    for variant, value in zip(VARIANTS, (selkies, novnc)):
        doc['variants'][variant]['base_digest'] = value
    return validate(doc)


def build_fields(doc, variant):
    # Old locks remain readable by the updater, but cannot drive a build.
    require_bc5(doc['bcompare']['version'])
    pins = doc['variants'][variant]
    ref = pins['base_image'].rsplit(':', 1)[0] + '@' + pins['base_digest']
    return dict(gpg_fpr=fingerprint(), bc_version=doc['bcompare']['version'],
                bc_deb_sha256=doc['bcompare']['deb_sha256'], base_ref=ref,
                base_digest=pins['base_digest'])


def content_key(fields, variant):
    h = hashlib.sha256(json.dumps(fields, sort_keys=True, separators=(',', ':')).encode())
    for path in (variant, '.github/ci', '.github/workflows/_reusable-publish.yml', '.trivyignore.yaml', 'scripts/sync-beyondcompare-certs.sh'):
        h.update(subprocess.check_output(['git', 'ls-tree', 'HEAD', '--', path]))
    return h.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cmd = parser.add_subparsers(dest='command', required=True)
    for opt in ('validate', 'tag', 'inputs', 'candidate', 'update', 'pr-inputs'):
        ap = cmd.add_parser(opt)
        if opt in ('tag', 'inputs'):
            ap.add_argument('variant', choices=VARIANTS)
        if opt in ('candidate', 'update'):
            for arg in ('version', 'checksum', 'selkies_digest', 'novnc_digest'):
                ap.add_argument(arg)
    args = parser.parse_args()
    doc = load()
    fingerprint()
    if args.command == 'validate':
        return
    if args.command == 'tag':
        print(doc['variants'][args.variant]['base_image'])
        return
    if args.command in ('candidate', 'update'):
        proposed = candidate(doc, args.version, args.checksum, args.selkies_digest, args.novnc_digest)
        if args.command == 'candidate':
            for variant in VARIANTS:
                fields = build_fields(proposed, variant)
                outputs({f'{variant}_base_ref': fields['base_ref'],
                         f'{variant}_base_digest': fields['base_digest']})
            outputs(dict(bc_version=args.version, bc_deb_sha256=args.checksum, gpg_fpr=fingerprint()))
            return
        if proposed != doc:
            proposed['updated_at'] = dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
            fd, tmp = tempfile.mkstemp(prefix='.build-lock-', dir=LOCK.parent)
            try:
                with os.fdopen(fd, 'w', encoding='utf-8') as fh:
                    json.dump(proposed, fh, indent=2)
                    fh.write('\n')
                os.chmod(tmp, LOCK.stat().st_mode & 0o777)
                os.replace(tmp, LOCK)
            finally:
                Path(tmp).unlink(missing_ok=True)
        outputs(dict(changed=str(proposed != doc).lower(), bc_version=args.version))
        return
    if not doc['bootstrapped']:
        raise ValueError('run Update Build Lockfile and merge the reviewed pins before releasing')
    if args.command == 'pr-inputs':
        for variant in VARIANTS:
            fields = build_fields(doc, variant)
            outputs({f'{variant}_base_ref': fields['base_ref']})
        outputs(dict(bc_version=doc['bcompare']['version'], bc_deb_sha256=doc['bcompare']['deb_sha256'], gpg_fpr=fingerprint()))
        return
    fields = build_fields(doc, args.variant)
    fields['build_inputs'] = content_key(fields, args.variant)
    outputs(fields)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        sys.exit(f'Lockfile error: {exc}')
