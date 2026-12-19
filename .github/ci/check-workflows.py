#!/usr/bin/env python3
"""Check remote action pins and shell expression hygiene without executing workflows."""
from pathlib import Path
import re
import sys

import yaml

PIN = re.compile(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*@[0-9a-f]{40}')
COMMENT = re.compile(r'#\s+v[0-9]+\.[0-9]+\.[0-9]+(?:[-+][A-Za-z0-9.-]+)?\s*$')


def check(path):
    text = path.read_text(encoding='utf-8')
    lines = text.splitlines()
    errors = []
    seen = set()

    def visit(node):
        if id(node) in seen:
            return
        seen.add(id(node))
        if isinstance(node, yaml.MappingNode):
            for key, val in node.value:
                if isinstance(key, yaml.ScalarNode) and isinstance(val, yaml.ScalarNode):
                    line = val.start_mark.line + 1
                    if key.value == 'uses':
                        ref = val.value
                        if ref.startswith('./'):
                            pass
                        elif not PIN.fullmatch(ref) or not COMMENT.search(lines[line - 1][val.end_mark.column:]):
                            errors.append((line, f'{ref}: use an immutable full SHA and a # vX.Y.Z comment'))
                        elif ref.startswith('sigstore/cosign-installer@') and not re.search(r'#\s+v3\.', lines[line - 1][val.end_mark.column:]):
                            errors.append((line, 'cosign-installer must stay on the v3 release line'))
                    if key.value == 'run' and ('$' + '{{') in val.value:
                        errors.append((line, 'Bind GitHub expressions via env:, not inside run:'))
                visit(val)
        elif isinstance(node, yaml.SequenceNode):
            for item in node.value:
                visit(item)

    visit(yaml.compose(text, Loader=yaml.SafeLoader))
    return errors


def main():
    paths = sorted({*Path('.github/workflows').glob('*.y*ml'), *Path('.github/actions').rglob('action.y*ml')})
    failed = False
    for path in paths:
        for line, message in check(path):
            print(f'::error file={path},line={line}::{message}')
            failed = True
    return int(failed)


if __name__ == '__main__':
    sys.exit(main())
