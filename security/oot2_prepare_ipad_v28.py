#!/usr/bin/env python3
"""Complete immutable runtime/translator, plus isolated runner metadata exporter."""
import hashlib,json,subprocess
from pathlib import Path
try:
    from .oot2_patch_nup_release import INJECTION
    from .oot2_v28_profile import verify_profile
except ImportError:
    from oot2_patch_nup_release import INJECTION
    from oot2_v28_profile import verify_profile
PIN='5cefc63420aa12683a38a910160703610608a481'
CHAIN='6fb7777ce1a5'
TITLE='0400486024DEC000'
ANCHOR = "    aoc = stage_external_dlc(work, aoc_dir) if aoc_dir is not None else extract_aoc(nx, keys, repo, work, app, fam, logs, **({'nsz': nsz} if nsz is not None else {}))\n"

def nup_release_source(code):
    if code.count(ANCHOR) != 1 or 'OOT2_RUNNER_NUP_RELEASE_V1' in code:
        raise ValueError('v28 NUP lifecycle anchor')
    injection = INJECTION.replace('and not g.get("programs", "")',
        'and not g.get("programs", "")\n            and not fam["nup"].siblings\n            and aoc_dir is None')
    # Upstream accepts several NUPs. This optimization is safe for the one
    # runner-owned container only, after extraction and the existing identity checks.
    injection = injection.replace(
        'and nup is not None\n            and Path(nup).resolve() == expected',
        'and len(nup) == 1\n            and nup[0].resolve() == expected',
    )
    injection = injection.replace(
        'and not fam["nup"].siblings',
        'and not fam["nup"].siblings\n'
        '            and len(fam["nup"].nups) == 1\n'
        '            and fam["nup"].nups[0].path.resolve() == expected',
    ).replace("fam['nup'].toc_sha", "fam['nup'].nups[0].toc_sha")
    result = code.replace(ANCHOR, ANCHOR + injection)
    compile(result, 'build_ipa_from_nsp.py', 'exec')
    return result

def recipe():return hashlib.sha256(Path(__file__).with_name('oot2_ipad_v28_manifest.json').read_bytes()).hexdigest()
def prepare(root):
    root=Path(root).resolve();m=json.loads(Path(__file__).with_name('oot2_ipad_v28_manifest.json').read_text())
    if hashlib.sha256(Path(__file__).with_name('oot2_ipad_v28_defaults.env').read_bytes()).hexdigest()!=m['defaults_sha256']:raise ValueError('v28 defaults identity')
    if subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip()!=PIN:raise ValueError('v28 exact upstream pin')
    for name,h in m['originals'].items():
        p=root/name
        if p.is_symlink() or hashlib.sha256(p.read_bytes()).hexdigest()!=h:raise ValueError('v28 input identity')
    chain=subprocess.check_output(['python3',str(root/'dm/gfx/tools/dmsh_chain.py')],text=True).strip()
    if chain!=CHAIN:raise ValueError('v28 actual translation chain')
    patch=Path(__file__).with_name('oot2_ipad_v28_native.patch')
    if hashlib.sha256(patch.read_bytes()).hexdigest()!=m['patch_sha256']:raise ValueError('v28 tool patch identity')
    subprocess.run(['git','-C',str(root),'apply','--check',str(patch.resolve())],check=True)
    verify_profile(root,m['registered_profile'])
    script=root/'scripts/build_ipa_from_nsp.py';code=script.read_text()
    if "if fam['nup'].siblings:" not in code or 'nup = nup_files(nsp_dir)' not in code:raise ValueError('v28 NUP sibling contract')
    code=nup_release_source(code)
    subprocess.run(['git','-C',str(root),'apply',str(patch.resolve())],check=True)
    script.write_text(code)
    (root/'.oot2-v28.json').write_text(json.dumps({'base':PIN,'chain':CHAIN,'recipe_sha256':recipe()})+'\n')
    print('PASS: complete official v28 source; actual new shader chain '+CHAIN)
if __name__=='__main__':
    import sys;prepare(sys.argv[1])
