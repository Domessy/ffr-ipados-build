"""Only synthetic rewritten modules and metadata, never a real game kit."""
from pathlib import Path
import os
import hashlib
import json
import shutil
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from security import oot2_export_buildkit as kit
from security import oot2_gateway as gw
from security import ffr_ssh_gate as gate


class BuildkitTests(unittest.TestCase):
    def setUp(self):
        # Synthetic files below deliberately describe upstream-v4. Do not let
        # a real build job's variant change their identity underneath the test.
        variant=patch.dict(os.environ,{'OOT2_RUNTIME_VARIANT':'upstream-v4'})
        variant.start();self.addCleanup(variant.stop)
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name).resolve()
        self.source = self.root / 'nxnative'
        self.gen = self.source / 'dm/ios/Gen'
        self.patched = self.root / 'oot2-work/patched_v131072'
        files = {'oot2-work/patched_v131072/main.patched.bin': b'synthetic rewritten code',
                 'oot2-work/patched_v131072/main.fixups.tsv': b'synthetic relocations',
                 'oot2-work/patched_v131072/prod.keys': b'NEVER export this fixture',
                 'oot2-work/extract/v131072/RomFS.img': b'NEVER export this fixture',
                 'nxnative/dm/gfx/nvn/dmsh_chain.h': f'#define DMSH_CHAIN "{kit.CHAIN}"'.encode(),
                 'nxnative/dm/ios/Gen/dm/c1_full.tsv': b'c1 stamp',
                 'nxnative/dm/ios/Gen/dm/env.txt': b'DM_GUEST_FILE=1\n',
                 'nxnative/dm/ios/Gen/Info.plist': b'synthetic app metadata',
                 f'nxnative/dm/games/{kit.TITLE}/game.tsv': b'synthetic profile',
                 f'nxnative/dm/games/{kit.TITLE}/c1_full.tsv': b'c1 stamp',
                 f'nxnative/dm/host/gen/{kit.TITLE}/game_profile.h': b'synthetic header'}
        for name, data in files.items():
            p = self.root / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)

    def test_capture_selects_only_rebuild_inputs_and_no_keys_or_romfs(self):
        with patch.object(kit.subprocess, 'check_output', return_value=kit.PIN):
            files = kit.collect(self.root)
        self.assertIn('patched/main.patched.bin', files)
        self.assertIn('Gen/dm/env.txt', files)
        self.assertFalse(any('prod.keys' in n or 'RomFS' in n for n in files))

    def test_v10_collection_uses_actual_job_identity(self):
        with patch.dict(os.environ,{'OOT2_RUNTIME_VARIANT':'ipad-v10'}):
            pin,chain,recipe=kit.build_identity()
            self.assertEqual(pin,'e4b0d9b75d39c41c10fdcfec2f0b070df496d7e5')
            self.assertEqual(chain,'a9bfaeb9fa8c');self.assertEqual(len(recipe),64)
            (self.source/'dm/gfx/nvn/dmsh_chain.h').write_text(f'#define DMSH_CHAIN "{chain}"')
            with patch.object(kit.subprocess,'check_output',return_value=pin):
                self.assertIn('patched/main.patched.bin',kit.collect(self.root))

    def test_v11_collection_uses_actual_job_identity(self):
        with patch.dict(os.environ,{'OOT2_RUNTIME_VARIANT':'ipad-v11'}):
            pin,chain,recipe=kit.build_identity()
            self.assertEqual(pin,'0b5fd6020093407af8bb5ad166e78e00bd2b7242')
            self.assertEqual(chain,'03a3ac831bfb');self.assertEqual(len(recipe),64)
            (self.source/'dm/gfx/nvn/dmsh_chain.h').write_text(f'#define DMSH_CHAIN "{chain}"')
            with patch.object(kit.subprocess,'check_output',return_value=pin):
                self.assertIn('patched/main.patched.bin',kit.collect(self.root))

    def test_v12_collection_uses_actual_job_identity(self):
        with patch.dict(os.environ,{'OOT2_RUNTIME_VARIANT':'ipad-v12'}):
            pin,chain,recipe=kit.build_identity()
            self.assertEqual(pin,'087faba98da29811e59e52658e1d51715258830e')
            self.assertEqual(chain,'d80be0f9fadd');self.assertEqual(len(recipe),64)
            (self.source/'dm/gfx/nvn/dmsh_chain.h').write_text(f'#define DMSH_CHAIN "{chain}"')
            with patch.object(kit.subprocess,'check_output',return_value=pin):
                self.assertIn('patched/main.patched.bin',kit.collect(self.root))

    def test_ipad_v6_identity_and_separate_kit_route(self):
        import os, json, hashlib
        with patch.dict(os.environ, {'OOT2_RUNTIME_VARIANT':'ipad-v6'}):
            pin,chain,recipe=kit.build_identity()
        self.assertEqual(pin,'8d5d4f1b04610fef5a96521c72a4263d68794959')
        self.assertEqual(chain,'0c434f1b68df')
        self.assertEqual(len(recipe),64)
        with patch.object(gate,'receive_file') as receive:
            self.assertEqual(gw.dispatch('oot2-write-host-kit-v6',gate),0)
            receive.assert_called_once_with('OOT2HostKit-v6.tar.zst',1<<30)

    def test_ipad_v7_identity_and_kit_are_isolated(self):
        import os
        with patch.dict(os.environ, {'OOT2_RUNTIME_VARIANT':'ipad-v7'}):
            pin,chain,recipe=kit.build_identity()
        self.assertEqual(pin,'2f131edc1b4586f89dd20b0d3de8e4f92ac3f74b')
        self.assertEqual(chain,'bc8830d4ba5a')
        self.assertEqual(len(recipe),64)
        with patch.object(gate,'receive_file') as receive:
            self.assertEqual(gw.dispatch('oot2-write-host-kit-v7',gate),0)
            receive.assert_called_once_with('OOT2HostKit-v7.tar.zst',1<<30)

    def test_ipad_v8_identity_and_kit_are_isolated(self):
        import os
        with patch.dict(os.environ, {'OOT2_RUNTIME_VARIANT':'ipad-v8'}):
            pin,chain,recipe=kit.build_identity()
        self.assertEqual(pin,'ccd834e06a3938834bb5579e2ccc6a0ad13d3970')
        self.assertEqual(chain,'d24f05cf9d78')
        self.assertEqual(len(recipe),64)
        with patch.object(gate,'receive_file') as receive:
            self.assertEqual(gw.dispatch('oot2-write-host-kit-v8',gate),0)
            receive.assert_called_once_with('OOT2HostKit-v8.tar.zst',1<<30)

    def test_wrong_revision_and_incomplete_profile_fail_before_export(self):
        with patch.object(kit.subprocess, 'check_output', return_value='0' * 40):
            with self.assertRaises(ValueError):
                kit.collect(self.root)
        (self.gen / 'dm/c1_full.tsv').write_bytes(b'another build')
        with patch.object(kit.subprocess, 'check_output', return_value=kit.PIN):
            with self.assertRaisesRegex(ValueError, 'profile'):
                kit.collect(self.root)

    def derived_profile(self):
        profile = self.root / 'oot2-work/profile' / kit.TITLE
        profile.mkdir(parents=True)
        (profile / 'game.tsv').write_text('generated profile')
        (profile / 'c1_full.tsv').write_bytes((self.gen / 'dm/c1_full.tsv').read_bytes())
        return profile

    def test_derived_profile_rejects_external_or_chained_patches_symlink(self):
        profile = self.derived_profile()
        patches = profile / 'patches.py'
        unrelated = self.root / 'oot2-work/extract/v131072/RomFS.img'
        canonical = self.source / 'dm/games' / kit.TITLE / 'patches.py'
        with patch.object(kit.subprocess, 'check_output', return_value=kit.PIN):
            patches.symlink_to(unrelated)
            with self.assertRaisesRegex(ValueError, 'symlink'):
                kit.collect(self.root)
            patches.unlink()
            canonical.symlink_to(unrelated)
            patches.symlink_to(canonical)
            with self.assertRaisesRegex(ValueError, 'symlink'):
                kit.collect(self.root)

    def test_symlink_and_total_bound_fail_closed(self):
        (self.gen / 'dm/link.txt').symlink_to(self.root / 'oot2-work/extract/v131072/RomFS.img')
        with patch.object(kit.subprocess, 'check_output', return_value=kit.PIN):
            with self.assertRaisesRegex(ValueError, 'symlink'):
                kit.collect(self.root)
        (self.gen / 'dm/link.txt').unlink()
        with patch.object(kit.subprocess, 'check_output', return_value=kit.PIN), patch.object(kit, 'LIMIT', 1):
            with self.assertRaises(ValueError):
                kit.collect(self.root)

    def test_fixed_upload_route_preserves_other_destinations(self):
        old = gate.OUTPUT
        with patch.object(gate, 'receive_file') as receive:
            self.assertEqual(gw.dispatch('oot2-write-host-kit-v1', gate), 0)
            receive.assert_called_once_with('OOT2HostKit-v4.tar.zst', 1 << 30)
            self.assertEqual(gw.dispatch('oot2-write-host-kit-v1 /tmp/x', gate), 126)
            receive.reset_mock()
            self.assertEqual(gw.dispatch('oot2-write-host-kit-v5', gate), 0)
            receive.assert_called_once_with('OOT2HostKit-v5.tar.zst', 1 << 30)
        self.assertEqual(gate.OUTPUT, old)

    def test_ipad_v5_kit_is_bound_to_its_shader_chain_and_recipe(self):
        with patch.dict(os.environ, {'OOT2_RUNTIME_VARIANT': 'ipad-v5'}):
            pin, chain, recipe = kit.build_identity()
            self.assertEqual(len(recipe), 64)
            header = self.source / 'dm/gfx/nvn/dmsh_chain.h'
            with patch.object(kit.subprocess, 'check_output', return_value=pin):
                with self.assertRaisesRegex(ValueError, 'revision/chain'):
                    kit.collect(self.root)
                header.write_text(f'#define DMSH_CHAIN "{chain}"')
                self.assertIn('patched/main.fixups.tsv', kit.collect(self.root))

    @unittest.skipUnless(shutil.which('zstd'), 'zstd unavailable; input filtering tests still run')
    def test_real_archive_contains_checked_manifest_and_exact_bytes(self):
        out = self.root / 'kit.tar.zst'
        profile = self.derived_profile()
        patches = self.source / 'dm/games' / kit.TITLE / 'patches.py'
        patches.write_bytes(b'# synthetic registered rewriter')
        (profile / 'patches.py').symlink_to(patches)
        with patch.object(kit.subprocess, 'check_output', return_value=kit.PIN):
            kit.export(self.root, out)
        proc = subprocess.Popen(['zstd', '-q', '-d', '-c', str(out)], stdout=subprocess.PIPE)
        try:
            with tarfile.open(fileobj=proc.stdout, mode='r|') as archive:
                data = {}
                for member in archive:
                    self.assertTrue(member.isfile())
                    data[member.name] = archive.extractfile(member).read()
                self.assertEqual(data[f'profile/{kit.TITLE}/patches.py'], patches.read_bytes())
        finally:
            proc.stdout.close()
            self.assertEqual(proc.wait(), 0)
        manifest = json.loads(data.pop('manifest.json'))
        self.assertFalse(manifest['host_only_rebuild_validated'])
        self.assertEqual(set(data), set(manifest['files']))
        for name, content in data.items():
            self.assertEqual(hashlib.sha256(content).hexdigest(), manifest['files'][name]['sha256'])
        with self.assertRaises(ValueError):
            kit.export(self.root, out)
