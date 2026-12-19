#!/usr/bin/env python3
"""Conservative GHCR retention; only recognized, non-active rollback versions."""
import argparse
from collections import defaultdict
import datetime as dt
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from lockfile import VARIANTS, VERSION, load

AGE = dt.timedelta(days=365)
# Match active variants only. Retired KasmVNC tags protect their versions as unknown tags.
ROLLBACK = re.compile(rf'(?P<version>{VERSION})-(?P<identity>[0-9a-f]{{7}}|[0-9a-f]{{40}}|[0-9a-f]{{64}})-(?P<variant>selkies|novnc)')
STAGE = re.compile(r'candidate-[0-9]+-[0-9]+-(selkies|novnc)')
ALIAS = re.compile(rf'(?P<version>{VERSION})-(?P<variant>selkies|novnc)')


def classify(record):
    tags = record.get('metadata', {}).get('container', {}).get('tags', [])
    if not isinstance(tags, list) or not tags or any(not isinstance(tag, str) for tag in tags):
        return None
    recognized = []
    rollback = False
    staged = set()
    for tag in tags:
        stage = STAGE.fullmatch(tag)
        if stage:
            staged.add(stage[1])
            continue
        match = ROLLBACK.fullmatch(tag)
        rollback |= match is not None
        match = match or ALIAS.fullmatch(tag)
        if not match:
            return None  # rolling aliases, staging tags and unexpected tags protect this record
        recognized.append((match['variant'], match['version']))
    if rollback and len(set(recognized)) == 1 and staged <= {recognized[0][0]}:
        return recognized[0]
    return None


def updated(record):
    date = dt.datetime.fromisoformat(record['updated_at'].replace('Z', '+00:00'))
    if date.tzinfo is None:
        raise ValueError('GHCR timestamp lacks a time zone')
    return date


def candidates(records, active, now):
    by_variant = {v: defaultdict(list) for v in VARIANTS}
    protected_releases = set()
    for record in records:
        group = classify(record)
        if group is not None:
            variant, version = group
            if version != active:
                by_variant[variant][version].append((updated(record), record))
        else:
            tags = record.get('metadata', {}).get('container', {}).get('tags', [])
            if any(tag in ('latest', *VARIANTS) for tag in tags):
                for tag in tags:
                    match = ROLLBACK.fullmatch(tag) or ALIAS.fullmatch(tag)
                    if match:
                        protected_releases.add((match['variant'], match['version']))
    result = []
    for variant, groups in by_variant.items():
        historical = {key: group for key, group in groups.items() if (variant, key) not in protected_releases}
        latest = sorted(historical, key=lambda key: (max(date for date, _ in historical[key]), key), reverse=True)
        for version in latest[2:]:  # keep all versions of the two newest distinct historical releases
            result.extend((variant, version, record) for when, record in historical[version] if now - when >= AGE)
    return result


def gh(*args):
    return subprocess.check_output(['gh', 'api', *args], text=True)


def inventory(path):
    pages = json.loads(gh('--paginate', '--slurp', f'{path}?per_page=100'))
    if not isinstance(pages, list) or any(not isinstance(page, list) for page in pages):
        raise ValueError('unexpected GHCR response')
    return [record for page in pages for record in page]


def snapshot(record):
    return record['id'], record['updated_at'], sorted(record['metadata']['container']['tags'])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--delete', action='store_true')
    live = p.parse_args().delete
    if live and (os.environ.get('PRUNE_ENABLED') != 'true' or os.environ.get('GITHUB_REF') != 'refs/heads/main'):
        raise ValueError('live pruning requires the opt-in and protected main ref')
    doc = load()
    if not doc['bootstrapped']:
        print('Lockfile is not bootstrapped; nothing will be pruned.')
        return
    active = doc['bcompare']['version']
    owner = os.environ['GITHUB_REPOSITORY_OWNER']
    kind = json.loads(gh(f'users/{owner}'))['type']
    if kind not in ('User', 'Organization'):
        raise ValueError('unrecognized GHCR owner type')
    scope = 'orgs' if kind == 'Organization' else 'users'
    api = f'{scope}/{owner.lower()}/packages/container/beyondcompare/versions'
    now = dt.datetime.now(dt.timezone.utc)
    selected = candidates(inventory(api), active, now)
    summary = Path(os.environ['GITHUB_STEP_SUMMARY'])
    with summary.open('a', encoding='utf-8') as out:
        print(f'### GHCR retention ({"live" if live else "dry-run"})', file=out)
        if not selected:
            print('\nNo eligible historical records.', file=out)
        for variant, version, record in selected:
            target = record['id']
            if type(target) is not int or target <= 0:
                raise ValueError('invalid GHCR record ID')
            if live:
                head = gh(f'repos/{os.environ["GITHUB_REPOSITORY"]}/git/ref/heads/main', '--jq', '.object.sha').strip()
                if head != os.environ['GITHUB_SHA']:
                    raise ValueError('main advanced; stop pruning and reconcile from a fresh snapshot')
                allowed = [r for _, _, r in candidates(inventory(api), active, now) if r['id'] == target]
                detail = json.loads(gh(f'{api}/{target}'))
                if len(allowed) != 1 or snapshot(allowed[0]) != snapshot(record) or snapshot(detail) != snapshot(record):
                    print(f'\nSkipped {target}: tags or retention eligibility changed.', file=out)
                    continue
                gh('-X', 'DELETE', f'{api}/{target}')
            print(f'\n- {"Deleted" if live else "Would delete"} `{variant}` release `{version}`, GHCR ID `{target}`, updated `{record["updated_at"]}`.', file=out)


if __name__ == '__main__':
    try:
        main()
    except (KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError) as exc:
        sys.exit(f'Retention stopped: {exc}')
