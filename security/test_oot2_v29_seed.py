"""Validate the use of a mixed-version upstream seed with the v131072 shader map."""

from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from security.oot2_v29_seed import FRAGMENT_OVERRIDE, select_seed


class V29SeedTests(unittest.TestCase):
    def test_selects_render_compute_and_mesh_only_when_all_shaders_exist(self):
        known = '1234567890abcdef'
        missing = 'fedcba0987654321'
        rows = ['R\tfirst', 'R\tsecond', f'C\t{known}_b', f'C\t{missing}_b', f'M\t{missing}\tmesh']
        output = '\n'.join([
            f'{known}_b\t0\t{known}_b\t1\t' + '00' * (FRAGMENT_OVERRIDE + 2),
            f'{known}_b\t0\t{missing}_b\t1\t' + '01' + '00' * (FRAGMENT_OVERRIDE + 1),
            f'{known}_b\t4\t\t0\tcanonical-3',
        ])
        with patch('security.oot2_v29_seed.subprocess.run', return_value=SimpleNamespace(stdout=output)) as run:
            seed, kept, omitted, unreconstructable, normalized = select_seed('\n'.join(rows), {known}, Path('/parser'))
        self.assertEqual(seed.splitlines(), [rows[0], rows[2]])
        self.assertEqual(kept, {'R': 1, 'C': 1})
        self.assertEqual(omitted, {'R': 1, 'C': 1, 'M': 1})
        self.assertEqual(unreconstructable, 0)
        self.assertEqual(normalized, {})
        self.assertEqual(run.call_args.kwargs['input'], 'R\tfirst\nR\tsecond\nM\tmesh\n')

    def test_rejects_malformed_native_pipeline(self):
        with patch('security.oot2_v29_seed.subprocess.run', return_value=SimpleNamespace(stdout='-\n')):
            with self.assertRaisesRegex(ValueError, 'invalid v29 native prewarm row'):
                select_seed('R\tinvalid', set(), Path('/parser'))

    def test_fragment_override_requires_recorded_readable_tile_state(self):
        known = '1234567890abcdef'
        rows = ['R\tplain', 'R\tincomplete', 'R\treadable-tile']
        output = '\n'.join(
            f'{known}_b\t0\t{known}_b\t1\t' + '00' * FRAGMENT_OVERRIDE + suffix
            for suffix in ('0000', '0100', '0101')
        )
        with patch('security.oot2_v29_seed.subprocess.run', return_value=SimpleNamespace(stdout=output)):
            seed, kept, omitted, unreconstructable, normalized = select_seed('\n'.join(rows), {known}, '/parser')
        self.assertEqual(seed.splitlines(), [rows[0], rows[2]])
        self.assertEqual(kept, {'R': 2})
        self.assertEqual(omitted, {})
        self.assertEqual(unreconstructable, 1)

    def test_accounts_for_legacy_duplicates_and_rejected_alpha_to_coverage(self):
        known = '1234567890abcdef'
        native = f'{known}_b\t0\t{known}_b\t1\t' + '00' * (FRAGMENT_OVERRIDE + 2)
        with patch('security.oot2_v29_seed.subprocess.run',
                   return_value=SimpleNamespace(stdout=f'{native}\n{native}\n!a2c\n')):
            seed, kept, omitted, incomplete, normalized = select_seed(
                'R\tcurrent\nR\tlegacy\nR\tinvalid\n', {known}, '/parser')
        self.assertEqual(seed, 'R\tcurrent\n')
        self.assertEqual((kept, omitted, incomplete), ({'R': 1}, {}, 0))
        self.assertEqual(normalized, {'duplicate_R': 1, 'invalid_a2c_R': 1})
