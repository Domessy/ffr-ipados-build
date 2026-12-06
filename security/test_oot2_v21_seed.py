"""Validate the use of a mixed-version upstream seed with the v131072 shader map."""

from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from security.oot2_v21_seed import select_seed


class V21SeedTests(unittest.TestCase):
    def test_selects_render_compute_and_mesh_only_when_all_shaders_exist(self):
        known = '1234567890abcdef'
        missing = 'fedcba0987654321'
        rows = ['R\tfirst', 'R\tsecond', f'C\t{known}_b', f'C\t{missing}_b', f'M\t{missing}\tmesh']
        output = '\n'.join([
            f'{known}_b\t0\t{known}_b\t1\tcanonical-1',
            f'{known}_b\t0\t{missing}_b\t1\tcanonical-2',
            f'{known}_b\t4\t\t0\tcanonical-3',
        ])
        with patch('security.oot2_v21_seed.subprocess.run', return_value=SimpleNamespace(stdout=output)) as run:
            seed, kept, omitted = select_seed('\n'.join(rows), {known}, Path('/parser'))
        self.assertEqual(seed.splitlines(), [rows[0], rows[2]])
        self.assertEqual(kept, {'R': 1, 'C': 1})
        self.assertEqual(omitted, {'R': 1, 'C': 1, 'M': 1})
        self.assertEqual(run.call_args.kwargs['input'], 'R\tfirst\nR\tsecond\nM\tmesh\n')

    def test_rejects_malformed_native_pipeline(self):
        with patch('security.oot2_v21_seed.subprocess.run', return_value=SimpleNamespace(stdout='-\n')):
            with self.assertRaisesRegex(ValueError, 'invalid v21 native prewarm row'):
                select_seed('R\tinvalid', set(), Path('/parser'))
