"""Select the official prewarm rows that match the packed v131072 shader map."""

import collections
import re
import subprocess
from pathlib import Path

# Stable prefix of the pinned pso_skey: two 24-byte names, three stage/merge
# bytes, then fz and fz_desc.kind. The native parser emits canonical hex.
FRAGMENT_OVERRIDE = 2 * 24 + 3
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
            raise ValueError('unexpected v28 prewarm seed row')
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
    unreconstructable = 0
    normalized = collections.Counter()
    for line, fields in rows:
        kind = fields[0]
        if kind == 'C':
            references = [fields[1]]
        else:
            raw = next(parsed_rows, '')
            if raw == '!a2c':
                normalized[f'invalid_a2c_{kind}'] += 1
                continue
            result = raw.split('\t')
            if len(result) != 5:
                raise ValueError('invalid v28 native prewarm row')
            vertex, _, fragment, _, identity = result
            task = fields[1] if kind == 'M' else '-'
            canonical_key = kind, task, identity
            if canonical_key in canonical:
                normalized[f'duplicate_{kind}'] += 1
                continue
            canonical.add(canonical_key)
            references = [vertex, fragment, task]
        if any(shader_key(key) not in shader_keys for key in references if key not in ('', '-')):
            skipped[kind] += 1
            continue
        if kind == 'R':
            state = bytes.fromhex(identity)
            # warm_task only reconstructs kind 1 (readable-tile) overrides.
            if state[FRAGMENT_OVERRIDE] and state[FRAGMENT_OVERRIDE + 1] != 1:
                unreconstructable += 1
                continue
        selected.append(line)
        counts[kind] += 1
    if next(parsed_rows, None) is not None:
        raise ValueError('excess v28 native prewarm parser output')
    return '\n'.join(selected) + '\n', dict(counts), dict(skipped), unreconstructable, dict(normalized)


def build_parser(root, output):
    root, output = Path(root), Path(output)
    subprocess.run([
        'cc', '-O2', '-I', str(root / 'dm/gfx/nvn'),
        '-I', str(root / 'dm/gfx/nvn/include'), '-I', str(root / 'dm/host'),
        str(Path(__file__).with_name('oot2_v28_skey.c')), '-o', str(output),
    ], check=True)
    return output
