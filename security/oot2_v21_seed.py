"""Select the official prewarm rows that match the packed v131072 shader map."""

import collections
import re
import subprocess
from pathlib import Path

LIBRARY_KEY = re.compile(r'([0-9a-f]{16})(?:_b(?:gv)?)?')


def shader_key(name):
    match = LIBRARY_KEY.fullmatch(name)
    if match is None:
        raise ValueError('invalid shader name in the prewarm seed')
    return match[1]


def select_seed(text, shader_keys, parser):
    rows = []
    native = []
    for line in text.splitlines():
        if not line or line.startswith('#'):
            continue
        fields = line.split('\t')
        kind = fields[0]
        if kind not in ('R', 'C', 'M') or len(fields) != (3 if kind == 'M' else 2):
            raise ValueError('unexpected v21 prewarm seed row')
        rows.append((line, fields))
        if kind != 'C':
            native.append(kind + '\t' + fields[-1])
    parsed = subprocess.run(
        [str(parser)], input='\n'.join(native) + '\n',
        text=True, capture_output=True, check=True,
    ).stdout.splitlines()
    parsed_rows = iter(parsed)
    selected, counts, skipped = [], collections.Counter(), collections.Counter()
    canonical = set()
    for line, fields in rows:
        kind = fields[0]
        if kind == 'C':
            references = [fields[1]]
        else:
            result = next(parsed_rows, '').split('\t')
            if len(result) != 5:
                raise ValueError('invalid v21 native prewarm row')
            vertex, _, fragment, _, identity = result
            task = fields[1] if kind == 'M' else '-'
            canonical_key = kind, task, identity
            if canonical_key in canonical:
                raise ValueError('duplicate v21 native prewarm row')
            canonical.add(canonical_key)
            references = [vertex, fragment, task]
        if any(shader_key(key) not in shader_keys for key in references if key not in ('', '-')):
            skipped[kind] += 1
        else:
            selected.append(line)
            counts[kind] += 1
    if next(parsed_rows, None) is not None:
        raise ValueError('excess v21 native prewarm parser output')
    return '\n'.join(selected) + '\n', dict(counts), dict(skipped)


def build_parser(root, output):
    root, output = Path(root), Path(output)
    subprocess.run([
        'cc', '-O2', '-I', str(root / 'dm/gfx/nvn'),
        '-I', str(root / 'dm/gfx/nvn/include'), '-I', str(root / 'dm/host'),
        str(root / 'dm/tools/prewarm_skey.c'), '-o', str(output),
    ], check=True)
    return output
