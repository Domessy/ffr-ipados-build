"""Execute the inserted release guard using the actual pinned NUP reader."""
import ast
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

import oot2_nup_info


def check(root):
    sys.path.insert(0, str(root.resolve()))
    from dm.tools.tests.test_nsp_nup import nsp, pack_nup, npdm, write_nup

    # Execute the exact inserted statements. The rest of the packer needs the
    # iOS toolchain and isn't part of this check.
    main = next(node for node in ast.parse(Path(nsp.__file__).read_text()).body
                if isinstance(node, ast.FunctionDef) and node.name == '_main')
    index = next(i for i, node in enumerate(main.body)
                 if isinstance(node, ast.Assign)
                 and any(isinstance(target, ast.Name) and target.id == 'release'
                         for target in node.targets))
    release = compile(ast.Module(body=main.body[index:index + 2], type_ignores=[]),
                      nsp.__file__, 'exec')
    title = 0x0400486024DEC000
    version = 'v131072'
    with tempfile.TemporaryDirectory() as tmp:
        runner = Path(tmp).resolve()
        source = runner/'oot2-nup/OcarinaOfTime.nup'
        source.parent.mkdir()
        payload = {'exefs': {'main': b'test', 'main.npdm': npdm(title)}, 'romfs': {'asset': b'fixture'}}
        write_nup(source, [(0, title, 0, payload, b''), (1, title, 131072, payload, b'')])
        user_copy = runner/'original.nup'
        user_copy.write_bytes(source.read_bytes())
        paths = nsp.nup_files(source)
        app, family = nsp.scan_nup(paths, want=title)
        try:
            update = family['updates'][0][1]
            work = runner/'work'
            extracted = work/'extract'/version
            pack_nup.pack_version(family['nup'], update, family['base'], title, extracted)
            original = user_copy.read_bytes()
            namespace = dict(vars(nsp), nup=paths, platform='ios', app=app, pkg_ver=version,
                             versions=[version], fam=family, g={}, aoc_dir=None,
                             work=work, dirs={version: extracted})
            with patch.object(oot2_nup_info, 'MIN_BYTES', 0):
                identity = oot2_nup_info.release_identity(source)
            with patch.dict(os.environ, {'RUNNER_TEMP': str(runner),
                                         'OOT2_RELEASE_EPHEMERAL_NUP': str(source),
                                         'OOT2_RELEASE_EPHEMERAL_NUP_ID': identity}):
                exec(release, namespace)
            if source.exists() or not family['nup'].nups[0].mm.closed:
                raise ValueError('v28 test runner NUP was not released')
            if user_copy.read_bytes() != original or not (extracted/'RomFS.img').is_file():
                raise ValueError('v28 test original or RomFS was modified')
        finally:
            family['nup'].close()
    print('PASS: v28 NUP release with pinned reader and extracted RomFS.')


if __name__ == '__main__':
    check(Path(sys.argv[1]))
