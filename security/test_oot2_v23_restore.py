"""Resume requires a durable correct-chain cache; a real failure never finishes."""
from contextlib import redirect_stdout
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from security import oot2_v23_restore as r,oot2_v23_gateway as g,oot2_gateway as top


class V23RestoreTests(unittest.TestCase):
    def test_only_correct_chain_and_bounded_inventory_are_accepted(self):
        self.assertIsNone(r.parse_info('OOT2_V23_CACHE_EMPTY'))
        valid=f'OOT2_V23_CACHE_V1 100 200 5 {r.CHAIN} '+ 'a'*64
        self.assertEqual(r.parse_info(valid)['entries'],5)
        for text in (valid.replace(r.CHAIN,'03a3ac831bfb'),valid.replace('100 200','0 200'),valid+' x',valid.replace('100 200',f'100 {121<<30}')):
            with self.assertRaises(ValueError):r.parse_info(text)

    def test_pause_is_exposed_only_after_durable_receipt_and_only_once(self):
        for rc,allow,receipt,state in [(0,'1',None,'ready'),(75,'1',{'entries':5},'paused'),(75,'1',None,None),(75,'0',{'entries':5},None),(1,'1',{'entries':5},None)]:
            with tempfile.TemporaryDirectory() as d:
                output=Path(d)/'outputs'
                with patch.dict(os.environ,{'GITHUB_OUTPUT':str(output),'OOT2_ALLOW_PAUSE':allow}),patch.object(r.subprocess,'call',return_value=rc),patch.object(r,'remote_info',return_value=receipt):
                    if state:
                        r.job();self.assertEqual(output.read_text(),'state='+state+'\n')
                    else:
                        with self.assertRaises((ValueError,SystemExit)):r.job()
                        self.assertFalse(output.exists())

    def test_current_chain_and_complete_outputs_are_required(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'cas.db';key='a'*16;digest='b'*64
            rows={'index/'+key+'.json':json.dumps({'digest':digest,'code_fp':'c'*64,'rule_fp':'d'*64}).encode()}
            for suffix in ('mac/'+key+'_b.json','mac/'+key+'_b.metal','ios/'+key+'_b.json','ios/'+key+'_b.metallib'):
                rows['shader/'+digest+'/'+suffix]=json.dumps({'chain':r.CHAIN}).encode() if suffix.endswith('.json') else b'payload'
            with sqlite3.connect(p) as db:
                db.execute('CREATE TABLE blob(id INTEGER PRIMARY KEY,data BLOB)');db.execute('CREATE TABLE entry(name TEXT PRIMARY KEY,blob INTEGER)')
                for i,(name,data) in enumerate(rows.items()):db.execute('INSERT INTO blob VALUES(?,?)',(i,data));db.execute('INSERT INTO entry VALUES(?,?)',(name,i))
            self.assertEqual(r.verify_indices(p),1)
            with sqlite3.connect(p) as db:
                db.execute("UPDATE blob SET data=? WHERE id=(SELECT blob FROM entry WHERE name=?)",(json.dumps({'chain':'03a3ac831bfb'}).encode(),'shader/'+digest+'/ios/'+key+'_b.json'))
            with self.assertRaisesRegex(ValueError,'chain'):r.verify_indices(p)
            with sqlite3.connect(p) as db:
                db.execute('DELETE FROM entry WHERE name=?',('shader/'+digest+'/mac/'+key+'_b.metal',))
            with self.assertRaisesRegex(ValueError,'incomplete'):r.verify_indices(p)

    def test_top_gateway_cache_is_separate_and_parent_state_is_restored(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();old=root/'shader-cache-v14';old.mkdir();(old/'preserve').write_bytes(b'v11')
            output=root/'resultats';output.mkdir()
            parent=SimpleNamespace(CACHE=old,CONFLICTS=root/'old-conflicts',OUTPUT=output)
            def receive():
                self.assertEqual(parent.CACHE,root/'shader-cache-v23')
                self.assertEqual(parent.CONFLICTS,root/'shader-cache-conflicts-v23')
                (parent.CACHE/'index').mkdir(parents=True);(parent.CACHE/'index/a.json').write_bytes(b'index')
            parent.write_cache=receive
            with patch.object(top,'ROOT',root),patch.object(top,'OUTPUT',output):
                with redirect_stdout(io.StringIO()) as text:self.assertEqual(top.dispatch('oot2-cache-v23-info',parent),0)
                self.assertEqual(text.getvalue().strip(),'OOT2_V23_CACHE_EMPTY')
                self.assertEqual(top.dispatch('oot2-write-cache-v23',parent),0)
            self.assertEqual(parent.CACHE,old);self.assertEqual((old/'preserve').read_bytes(),b'v11')
            archive=root/'archive';archive.write_bytes(b'exact cache')
            with patch('security.oot2_cache_snapshot.snapshot',return_value=(archive,{'sqlite_bytes':200,'entries':5})) as snap:
                with redirect_stdout(io.StringIO()) as text:g.dispatch('oot2-cache-v23-info',parent,root,output,None)
                self.assertEqual(r.parse_info(text.getvalue())['sha256'],hashlib.sha256(archive.read_bytes()).hexdigest())
                snap.assert_called_once_with(root/'shader-cache-v23',root/'cache-transfer-v23',translations=True)

    def test_forced_command_imports_a_real_cache_tar(self):
        launcher = Path(__file__).with_name('ffr_ssh_gate.py').resolve()
        code = (
            'from pathlib import Path; import runpy,sys; '
            'Path.home = classmethod(lambda cls: Path(sys.argv[1])); '
            'sys.path.insert(0, str(Path(sys.argv[2]).parent)); '
            'runpy.run_path(sys.argv[2], run_name="__main__")'
        )
        archive = io.BytesIO()
        entry = 'index/' + 'a' * 16 + '.json'
        payload = b'{"synthetic":true}'
        with tarfile.open(fileobj=archive, mode='w:gz') as tar:
            member = tarfile.TarInfo(entry)
            member.size = len(payload)
            tar.addfile(member, io.BytesIO(payload))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'portage-ipados' / 'oot-switch2'
            root.mkdir(parents=True)
            previous = root / 'shader-cache-v15' / entry
            previous.parent.mkdir(parents=True)
            previous.write_bytes(b'previous cache')
            for expected in (b'FFR_CACHE_NEW=1 FFR_CACHE_REUSED=0', b'FFR_CACHE_NEW=0 FFR_CACHE_REUSED=1'):
                result = subprocess.run(
                    [sys.executable, '-c', code, directory, str(launcher)],
                    env=dict(os.environ, SSH_ORIGINAL_COMMAND='oot2-write-cache-v23'),
                    input=archive.getvalue(), capture_output=True, check=True,
                )
                self.assertIn(expected, result.stdout)
            self.assertEqual((root / 'shader-cache-v23' / entry).read_bytes(), payload)
            self.assertEqual(previous.read_bytes(), b'previous cache')

    def test_delivery_recovers_from_a_reboot_but_surfaces_other_errors(self):
        script = Path(__file__).with_name('oot2_deliver_v23.sh')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            ipa = root / 'input.ipa'
            ipa.write_bytes(b'compiled payload')
            fake_ssh = root / 'ssh'
            fake_ssh.write_text(
                '#!/bin/sh\n'
                'if [ "$DELIVERY_CASE" = rejected ]; then exit 1; fi\n'
                'if [ "$DELIVERY_CASE" = interrupted ]; then\n'
                '    echo "Connection reset by peer" >&2; exit 255\n'
                'fi\n'
                'if [ ! -f "$RECEIVED" ]; then\n'
                '    touch "$RECEIVED"\n'
                '    echo "ssh: connect to host test port 22: Operation timed out" >&2; exit 255\n'
                'fi\n'
                'cat > "$RECEIVED"\n'
            )
            fake_sleep = root / 'sleep'
            fake_sleep.write_text('#!/bin/sh\nexit 0\n')
            for executable in (fake_ssh, fake_sleep):
                executable.chmod(0o700)
            env = dict(os.environ, PATH=str(root) + os.pathsep + os.environ['PATH'],
                       RECEIVED=str(root / 'received'))
            for case, status in (('recover', 0), ('rejected', 1), ('interrupted', 255)):
                with self.subTest(case=case):
                    result = subprocess.run(
                        ['bash', str(script), str(ipa)], env=dict(env, DELIVERY_CASE=case),
                        capture_output=True, check=False,
                    )
                    self.assertEqual(result.returncode, status)
                    self.assertEqual(b'waiting 45 seconds' in result.stdout, case == 'recover')
            self.assertEqual((root / 'received').read_bytes(), ipa.read_bytes())

    @unittest.skipUnless(importlib.util.find_spec('yaml'), 'DAG check runs in the public venv with PyYAML')
    def test_workflow_only_continues_from_the_correct_job_outputs(self):
        import yaml
        root=Path(__file__).resolve().parents[1];p=root/'.github/workflows/prebake-oot2-full-v8.yml'
        text=p.read_text();jobs=yaml.safe_load(text)['jobs']
        self.assertEqual(jobs['resume']['needs'],['build'])
        self.assertIn("needs.build.outputs.state == 'paused'",jobs['resume']['if'])
        self.assertEqual(jobs['finish']['needs'],['build','resume'])
        self.assertIn("needs.resume.outputs.state == 'ready'",jobs['finish']['if'])
        self.assertIn("needs.build.outputs.state == 'ready'",jobs['finish']['if'])
        for name,allow in [('build','1'),('resume','0')]:
            steps=jobs[name]['steps'];compile_step=next(s for s in steps if s.get('id')=='compile')
            self.assertEqual(compile_step['env']['OOT2_ALLOW_PAUSE'],allow)
            checkpoint=next(s for s in steps if s['name']=='Save exact v23 compiled checkpoint and require receipt')
            self.assertIn(g.CHECKPOINT_SAVED,checkpoint['run'])
            self.assertIn(g.LOCAL_READY,next(s['run'] for s in steps if 'oot2-space-v1' in s.get('run','')))
            self.assertEqual(checkpoint['if'],"steps.compile.outputs.state == 'ready'")
            restores=[i for i,s in enumerate(steps) if 'oot2_v23_restore.py restore' in s.get('run','')]
            nup=[i for i,s in enumerate(steps) if 'security/oot2_transfer.py nup' in s.get('run','')]
            self.assertLess(restores[0],nup[0])
        self.assertIn(g.CHECKPOINT_INFO,next(s['run'] for s in jobs['finish']['steps'] if 'oot2-checkpoint-v23-info' in s.get('run','')))
        for name, job in jobs.items():
            scripts = '\n'.join(step.get('run','') for step in job['steps'])
            self.assertIn('bb6e5fc1b7030c414a4c6df21ad75d2280fced45', scripts)
            if name == 'finish':
                self.assertEqual(job['timeout-minutes'], 360)
                self.assertNotIn('security/oot2_v23_public.py', scripts)
                self.assertLess(scripts.index('tool_lock.py'), scripts.index('oot2-checkpoint-v23-info'))
            else:
                self.assertLess(scripts.index('security/oot2_v23_public.py'), scripts.index('oot2-write-checkpoint-v23'))
