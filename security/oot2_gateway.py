#!/usr/bin/env python3
"""Title-scoped SSH gateway for ONE original Switch 2 Ocarina NUP.

No Nintendo keys are required for a NUP. No shell command or arbitrary path
is accepted, and output/caches never share another game's workspace.
"""
from pathlib import Path
import json
import re
try:
    from .oot2_nup_info import TITLE, VERSION, SUPER, inspect, selected_romfs_bytes, release_identity, NupInvalid
except ImportError:  # forced-command gateway runs as a standalone script
    from oot2_nup_info import TITLE, VERSION, SUPER, inspect, selected_romfs_bytes, release_identity, NupInvalid

try:
    from .oot2_v9_gateway import ROUTES as V9_ROUTES
except ImportError:
    from oot2_v9_gateway import ROUTES as V9_ROUTES

try:
    from .oot2_v10_gateway import ROUTES as V10_ROUTES
except ImportError:
    from oot2_v10_gateway import ROUTES as V10_ROUTES

try:
    from .oot2_v11_gateway import ROUTES as V11_ROUTES
except ImportError:
    from oot2_v11_gateway import ROUTES as V11_ROUTES

try:
    from .oot2_v12_gateway import ROUTES as V12_ROUTES
except ImportError:
    from oot2_v12_gateway import ROUTES as V12_ROUTES

try:
    from .oot2_v15_gateway import ROUTES as V15_ROUTES
except ImportError:
    from oot2_v15_gateway import ROUTES as V15_ROUTES
try:
    from .oot2_v16_gateway import ROUTES as V16_ROUTES
except ImportError:
    from oot2_v16_gateway import ROUTES as V16_ROUTES
try:
    from .oot2_v17_gateway import ROUTES as V17_ROUTES
except ImportError:
    from oot2_v17_gateway import ROUTES as V17_ROUTES
try:
    from .oot2_v18_gateway import ROUTES as V18_ROUTES
except ImportError:
    from oot2_v18_gateway import ROUTES as V18_ROUTES
try:
    from .oot2_v19_gateway import ROUTES as V19_ROUTES
except ImportError:
    from oot2_v19_gateway import ROUTES as V19_ROUTES
try:
    from .oot2_v20_gateway import ROUTES as V20_ROUTES
except ImportError:
    from oot2_v20_gateway import ROUTES as V20_ROUTES
try:
    from .oot2_v21_gateway import ROUTES as V21_ROUTES
except ImportError:
    from oot2_v21_gateway import ROUTES as V21_ROUTES
try:
    from .oot2_v22_gateway import ROUTES as V22_ROUTES
except ImportError:
    from oot2_v22_gateway import ROUTES as V22_ROUTES
try:
    from .oot2_v23_gateway import ROUTES as V23_ROUTES
except ImportError:
    from oot2_v23_gateway import ROUTES as V23_ROUTES
try:
    from .oot2_v24_gateway import ROUTES as V24_ROUTES
except ImportError:
    from oot2_v24_gateway import ROUTES as V24_ROUTES
try:
    from .oot2_v25_gateway import ROUTES as V25_ROUTES
except ImportError:
    from oot2_v25_gateway import ROUTES as V25_ROUTES

try:
    from .oot2_v26_gateway import ROUTES as V26_ROUTES
except ImportError:
    from oot2_v26_gateway import ROUTES as V26_ROUTES

try:
    from .oot2_v27_gateway import ROUTES as V27_ROUTES
except ImportError:
    from oot2_v27_gateway import ROUTES as V27_ROUTES
try:
    from .oot2_v28_gateway import ROUTES as V28_ROUTES
except ImportError:
    from oot2_v28_gateway import ROUTES as V28_ROUTES
try:
    from .oot2_v29_gateway import ROUTES as V29_ROUTES
except ImportError:
    from oot2_v29_gateway import ROUTES as V29_ROUTES

try:
    from .oot2_v13_gateway import ROUTES as V13_ROUTES
except ImportError:
    from oot2_v13_gateway import ROUTES as V13_ROUTES

try:
    from .oot2_v14_gateway import ROUTES as V14_ROUTES
except ImportError:
    from oot2_v14_gateway import ROUTES as V14_ROUTES

try:
    from .oot2_v13_gateway import ROUTES as V13_ROUTES
except ImportError:
    from oot2_v13_gateway import ROUTES as V13_ROUTES

HOME = Path.home()
ROOT = HOME / "portage-ipados" / "oot-switch2"
SOURCE_LINK = ROOT / "source"
CACHE = ROOT / "shader-cache"
CONFLICTS = ROOT / "shader-cache-conflicts"
OUTPUT = ROOT / "resultats"

ROUTES = frozenset({
    "oot2-fullwarm-v8-write-next-slim", "oot2-fullwarm-v8-write-next-log",
    "oot2-fullwarm-v8-write-experimental-slim", "oot2-fullwarm-v8-write-experimental-log",
    "oot2-fullwarm-v8-info", "oot2-fullwarm-v8-read-kit", "oot2-fullwarm-v8-read-cache",
    "oot2-fullwarm-v8-write-cache", "oot2-fullwarm-v8-write-log", "oot2-fullwarm-v8-write-slim",
    "oot2-aot-v8-info", "oot2-aot-v8-read-input", "oot2-aot-v8-read-cache",
    "oot2-aot-v8-write-slim", "oot2-aot-v8-write-cache", "oot2-aot-v8-write-log",
    "oot2-diagnose-v1", "oot2-probe-v1", "oot2-manifest-v1", "oot2-space-v1",
    "oot2-read-nup", "oot2-read-cache", "oot2-write-cache",
    "oot2-write-ipa", "oot2-write-log",
    "oot2-read-metal-snapshot-v1",
    "oot2-metal-snapshot-info-v1",
    "oot2-release-preflight-v1",
    "oot2-read-resume-v5", "oot2-resume-v5-info",
    "oot2-read-resume-v6", "oot2-resume-v6-info",
    "oot2-read-resume-v8", "oot2-resume-v8-info",
    "oot2-read-resume-v9", "oot2-resume-v9-info",
    "oot2-read-resume-v11", "oot2-resume-v11-info",
    "oot2-write-host-kit-v7", "oot2-write-slim-v7", "oot2-local-bundle-v7-ready",
    "oot2-write-host-kit-v8", "oot2-write-slim-v8", "oot2-local-bundle-v8-ready",
    "oot2-write-host-kit-v1",
    "oot2-write-host-kit-v5", "oot2-write-host-kit-v6", "oot2-write-slim-v6", "oot2-local-bundle-v6-ready",
}) | V9_ROUTES | V10_ROUTES | V11_ROUTES | V12_ROUTES | V13_ROUTES | V14_ROUTES | V15_ROUTES | V16_ROUTES | V17_ROUTES | V18_ROUTES | V19_ROUTES | V20_ROUTES | V21_ROUTES | V22_ROUTES | V23_ROUTES | V24_ROUTES | V25_ROUTES | V26_ROUTES | V27_ROUTES | V28_ROUTES | V29_ROUTES


def nup_file():
    documents = (HOME / "Documents").resolve(strict=True)
    if not SOURCE_LINK.is_symlink():
        raise ValueError("source")
    folder = SOURCE_LINK.resolve(strict=True)
    if (not folder.is_dir() or folder.parent != documents
            or folder.name.casefold() != "the legend of zelda ocarina of time"):
        raise ValueError("source")
    files = sorted(p for p in folder.iterdir() if p.suffix.casefold() == ".nup")
    # Local selection is never supplied by the SSH client. Bind it to the
    # validated container's size and TOC, preserving every original NUP.
    selector = SOURCE_LINK.parent / "selected-nup.json"
    if selector.exists() or selector.is_symlink():
        if selector.is_symlink() or not selector.is_file() or selector.stat().st_size > 4096:
            raise ValueError("selection")
        try:
            chosen = json.loads(selector.read_text())
            if (not isinstance(chosen, dict) or set(chosen) != {"filename", "bytes", "toc_sha256"}
                    or not isinstance(chosen["filename"], str)
                    or chosen["filename"] in ("", ".", "..")
                    or "/" in chosen["filename"] or "\\" in chosen["filename"]
                    or type(chosen["bytes"]) is not int
                    or not isinstance(chosen["toc_sha256"], str)
                    or not re.fullmatch(r"[0-9a-f]{64}", chosen["toc_sha256"])):
                raise ValueError("selection")
            file = folder / chosen["filename"]
            if file not in files:
                raise ValueError("selection")
            inspect(file)  # Includes actual TOC digest verification.
            with file.open("rb") as stream:
                header = SUPER.unpack(stream.read(SUPER.size))
            if file.stat().st_size != chosen["bytes"] or header[5].hex() != chosen["toc_sha256"]:
                raise ValueError("selection")
        except (OSError, ValueError, TypeError, KeyError):
            raise ValueError("selection") from None
        return file
    if len(files) != 1:
        raise ValueError("count")
    file = files[0]
    inspect(file)
    return file


def diagnose():
    source = nup = False
    reason = "none"
    try:
        documents = (HOME / "Documents").resolve(strict=True)
        folder = SOURCE_LINK.resolve(strict=True) if SOURCE_LINK.is_symlink() else None
        source = bool(folder and folder.is_dir() and folder.parent == documents
                      and folder.name.casefold() == "the legend of zelda ocarina of time")
        if source:
            nup_file()
            nup = True
        else:
            reason = "source"
    except NupInvalid as exc:
        reason = exc.reason
    except (OSError, ValueError) as exc:
        reason = str(exc) if str(exc) in ("source", "count", "selection") else "source"
    print(f"OOT2_DIAG_V1 source={'ok' if source else 'fail'} "
          f"nup={'ok' if nup else 'fail'} reason={reason}")
    return 0


def dispatch(command, parent):
    if command not in ROUTES:
        return 126
    if command in V10_ROUTES:
        try:
            from .oot2_v10_gateway import dispatch as v10_dispatch
        except ImportError:
            from oot2_v10_gateway import dispatch as v10_dispatch
        return v10_dispatch(command,parent,ROOT,OUTPUT,lambda:release_identity(nup_file()))
    if command in V15_ROUTES:
        try:
            from .oot2_v15_gateway import dispatch as v15_dispatch
        except ImportError:
            from oot2_v15_gateway import dispatch as v15_dispatch
        return v15_dispatch(command,parent,ROOT,OUTPUT,lambda:release_identity(nup_file()))
    if command in V16_ROUTES:
        try:
            from .oot2_v16_gateway import dispatch as v16_dispatch
        except ImportError:
            from oot2_v16_gateway import dispatch as v16_dispatch
        return v16_dispatch(command,parent,ROOT,OUTPUT,lambda:release_identity(nup_file()))
    if command in V17_ROUTES:
        try:
            from .oot2_v17_gateway import dispatch as v17_dispatch
        except ImportError:
            from oot2_v17_gateway import dispatch as v17_dispatch
        return v17_dispatch(command,parent,ROOT,OUTPUT,lambda:release_identity(nup_file()))
    if command in V18_ROUTES:
        try:
            from .oot2_v18_gateway import dispatch as v18_dispatch
        except ImportError:
            from oot2_v18_gateway import dispatch as v18_dispatch
        return v18_dispatch(command,parent,ROOT,OUTPUT,lambda:release_identity(nup_file()))
    if command in V19_ROUTES:
        try:
            from .oot2_v19_gateway import dispatch as v19_dispatch
        except ImportError:
            from oot2_v19_gateway import dispatch as v19_dispatch
        return v19_dispatch(command,parent,ROOT,OUTPUT,lambda:release_identity(nup_file()))
    if command in V20_ROUTES:
        try:
            from .oot2_v20_gateway import dispatch as v20_dispatch
        except ImportError:
            from oot2_v20_gateway import dispatch as v20_dispatch
        return v20_dispatch(command,parent,ROOT,OUTPUT,lambda:release_identity(nup_file()))
    if command in V21_ROUTES:
        try:
            from .oot2_v21_gateway import dispatch as v21_dispatch
        except ImportError:
            from oot2_v21_gateway import dispatch as v21_dispatch
        return v21_dispatch(command,parent,ROOT,OUTPUT,lambda:release_identity(nup_file()))
    if command in V22_ROUTES:
        try:
            from .oot2_v22_gateway import dispatch as v22_dispatch
        except ImportError:
            from oot2_v22_gateway import dispatch as v22_dispatch
        return v22_dispatch(command,parent,ROOT,OUTPUT,lambda:release_identity(nup_file()))
    if command in V23_ROUTES:
        try:
            from .oot2_v23_gateway import dispatch as v23_dispatch
        except ImportError:
            from oot2_v23_gateway import dispatch as v23_dispatch
        return v23_dispatch(command,parent,ROOT,OUTPUT,lambda:release_identity(nup_file()))
    if command in V24_ROUTES:
        try:
            from .oot2_v24_gateway import dispatch as v24_dispatch
        except ImportError:
            from oot2_v24_gateway import dispatch as v24_dispatch
        return v24_dispatch(command,parent,ROOT,OUTPUT,lambda:release_identity(nup_file()))
    if command in V25_ROUTES:
        try:
            from .oot2_v25_gateway import dispatch as v25_dispatch
        except ImportError:
            from oot2_v25_gateway import dispatch as v25_dispatch
        return v25_dispatch(command,parent,ROOT,OUTPUT,lambda:release_identity(nup_file()))
    if command in V26_ROUTES:
        try:
            from .oot2_v26_gateway import dispatch as v26_dispatch
        except ImportError:
            from oot2_v26_gateway import dispatch as v26_dispatch
        return v26_dispatch(command,parent,ROOT,OUTPUT,lambda:release_identity(nup_file()))
    if command in V27_ROUTES:
        try:
            from .oot2_v27_gateway import dispatch as v27_dispatch
        except ImportError:
            from oot2_v27_gateway import dispatch as v27_dispatch
        return v27_dispatch(command,parent,ROOT,OUTPUT,lambda:release_identity(nup_file()))
    if command in V28_ROUTES:
        try:
            from .oot2_v28_gateway import dispatch as v28_dispatch
        except ImportError:
            from oot2_v28_gateway import dispatch as v28_dispatch
        return v28_dispatch(command,parent,ROOT,OUTPUT,lambda:release_identity(nup_file()))
    if command in V29_ROUTES:
        try:
            from .oot2_v29_gateway import dispatch as v29_dispatch
        except ImportError:
            from oot2_v29_gateway import dispatch as v29_dispatch
        return v29_dispatch(command,parent,ROOT,OUTPUT,lambda:release_identity(nup_file()))
    if command in V14_ROUTES:
        try:
            from .oot2_v14_gateway import dispatch as v14_dispatch
        except ImportError:
            from oot2_v14_gateway import dispatch as v14_dispatch
        return v14_dispatch(command,parent,ROOT,OUTPUT,lambda:release_identity(nup_file()))
    if command in V13_ROUTES:
        try:
            from .oot2_v13_gateway import dispatch as v13_dispatch
        except ImportError:
            from oot2_v13_gateway import dispatch as v13_dispatch
        return v13_dispatch(command,parent,ROOT,OUTPUT,lambda:release_identity(nup_file()))
    if command in V12_ROUTES:
        try:
            from .oot2_v12_gateway import dispatch as v12_dispatch
        except ImportError:
            from oot2_v12_gateway import dispatch as v12_dispatch
        return v12_dispatch(command,parent,ROOT,OUTPUT,lambda:release_identity(nup_file()))
    if command in V11_ROUTES:
        try:
            from .oot2_v11_gateway import dispatch as v11_dispatch
        except ImportError:
            from oot2_v11_gateway import dispatch as v11_dispatch
        return v11_dispatch(command,parent,ROOT,OUTPUT,lambda:release_identity(nup_file()))
    if command in V9_ROUTES:
        try:
            from .oot2_v9_gateway import dispatch as v9_dispatch
        except ImportError:
            from oot2_v9_gateway import dispatch as v9_dispatch
        return v9_dispatch(command, parent, ROOT, OUTPUT, lambda: release_identity(nup_file()))
    if command.startswith('oot2-fullwarm-v8-'):
        try:
            from .oot2_ipad_aot import digest, inspect_ipa, CHAIN, GPU
        except ImportError:
            from oot2_ipad_aot import digest, inspect_ipa, CHAIN, GPU
        kit = OUTPUT / 'OOT2HostKit-v8.tar.zst'
        cache = OUTPUT / 'OOT2Fullwarm-v8-g17g-cache.tar.gz'
        if command == 'oot2-fullwarm-v8-info':
            if kit.is_symlink() or cache.is_symlink(): raise ValueError('full prewarm symlink')
            print('OOT2_FULLWARM_V8', kit.stat().st_size, digest(kit),
                  cache.stat().st_size if cache.exists() else 0, digest(cache) if cache.exists() else '-')
            return 0
        if command in ('oot2-fullwarm-v8-read-kit', 'oot2-fullwarm-v8-read-cache'):
            parent.send_file(kit if command.endswith('-kit') else cache)
            return 0
        previous = parent.OUTPUT; parent.OUTPUT = OUTPUT
        try:
            if command == 'oot2-fullwarm-v8-write-cache':
                try:
                    from .oot2_pipeline_cache import receive_cache
                except ImportError:
                    from oot2_pipeline_cache import receive_cache
                receive_cache(parent, cache, fullwarm=True)
            elif command == 'oot2-fullwarm-v8-write-next-log': parent.receive_file('oot2-fullwarm-v8-next-private.log', 32 << 20)
            elif command == 'oot2-fullwarm-v8-write-experimental-log': parent.receive_file('oot2-fullwarm-v8-experimental-private.log', 32 << 20)
            elif command == 'oot2-fullwarm-v8-write-log': parent.receive_file('oot2-fullwarm-v8-private.log', 32 << 20)
            else:
                import zipfile, hashlib
                next_host = command == 'oot2-fullwarm-v8-write-next-slim'
                experimental = next_host or command == 'oot2-fullwarm-v8-write-experimental-slim'
                name = 'ZeldaOcarinaOfTime-v8-fullwarm-experimental-slim.ipa' if experimental else 'ZeldaOcarinaOfTime-v8-fullwarm-slim.ipa'
                if next_host: name = 'ZeldaOcarinaOfTime-v8-next-host-slim.ipa'
                parent.receive_file(name, 16 << 30)
                prefix = inspect_ipa(OUTPUT / name)
                with zipfile.ZipFile(OUTPUT / name) as z:
                    report = json.loads(z.read(prefix + 'pso/fullwarm.json'))
                    if report['chain'] != CHAIN or report['gpu'] != GPU or report['platform'] != 'ios':
                        raise ValueError('full prewarm target')
                    if experimental:
                        recipe = json.loads(Path(__file__).with_name('oot2_experimental_manifest.json').read_text())
                        marker = report.get('host', {}).get('host_experiment') or {}
                        if marker.get('chain') != CHAIN or marker.get('patch_sha256') != recipe['patch_sha256']:
                            raise ValueError('experimental host provenance')
                    if next_host:
                        recipe = json.loads(Path(__file__).with_name('oot2_next_manifest.json').read_text())
                        marker = report.get('host', {}).get('host_next') or {}
                        delta = report['host'].get('profile_delta') or {}
                        if marker.get('patch_sha256') != recipe['patch_sha256'] or marker.get('chain') != CHAIN or delta.get('kind') != 'ndsr-network-detection':
                            raise ValueError('next host provenance')
                    coverage = report['coverage']
                    try:
                        from .oot2_fullwarm import validate_render_coverage
                    except ImportError:
                        from oot2_fullwarm import validate_render_coverage
                    validate_render_coverage(coverage)
                    if (coverage['failed_tasks'] or coverage['stale_keys'] or not coverage['render_rows'] or not coverage['mesh_rows']
                        or coverage['mesh_rows'] != coverage['emitted_mesh']
                        or coverage['periods'] != len(report['archives'])): raise ValueError('full prewarm coverage')
                    z.getinfo(prefix + 'pso/' + GPU + '.mtl4a')
                    for filename, meta in report['archives'].items():
                        if not re.fullmatch(GPU + r'-prewarm-[0-9]{5}\.mtl4a', filename): raise ValueError('full prewarm filename')
                        item = z.getinfo(prefix + 'pso/' + filename)
                        if item.file_size != meta['bytes'] or item.file_size < 32: raise ValueError('full prewarm size')
                        h = hashlib.sha256()
                        with z.open(item) as stream:
                            while block := stream.read(8 << 20): h.update(block)
                        if h.hexdigest() != meta['sha256']: raise ValueError('full prewarm checksum')
                try:
                    from .oot2_local_bundle import bundle
                except ImportError:
                    from oot2_local_bundle import bundle
                stats = bundle(OUTPUT / name, ROOT / 'local-bundle-v6/extract/v131072/RomFS.img',
                    ROOT / 'local-bundle-v6/romfs-manifest.json',
                    OUTPUT / ('ZeldaOcarinaOfTime-ipad-v8-next-host-livecontainer.ipa' if next_host else 'ZeldaOcarinaOfTime-ipad-v8-fullwarm-experimental-livecontainer.ipa' if experimental else 'ZeldaOcarinaOfTime-ipad-v8-fullwarm-livecontainer.ipa'), expected_chain=CHAIN)
                (OUTPUT / ('ipad-v8-next-host-local-bundle-result.json' if next_host else 'ipad-v8-fullwarm-experimental-local-bundle-result.json' if experimental else 'ipad-v8-fullwarm-local-bundle-result.json')).write_text(json.dumps(stats, indent=2) + '\n')
                print('OOT2_FULLWARM_LOCAL_BUNDLE_OK', stats['ipa_bytes'])
        finally: parent.OUTPUT = previous
        return 0
    if command.startswith('oot2-aot-v8-'):
        try:
            from .oot2_ipad_aot import digest, inspect_ipa, CHAIN, GPU
        except ImportError:
            from oot2_ipad_aot import digest, inspect_ipa, CHAIN, GPU
        source = OUTPUT / 'ZeldaOcarinaOfTime-v8-aot-input.ipa'
        cache = OUTPUT / 'OOT2Aot-v8-g17g-cache.tar.gz'
        if command == 'oot2-aot-v8-info':
            inspect_ipa(source)
            if source.is_symlink() or cache.is_symlink(): raise ValueError('AOT input symlink')
            print('OOT2_AOT_V8', source.stat().st_size, digest(source),
                  cache.stat().st_size if cache.exists() else 0,
                  digest(cache) if cache.exists() else '-')
            return 0
        if command in ('oot2-aot-v8-read-input', 'oot2-aot-v8-read-cache'):
            parent.send_file(source if command.endswith('-input') else cache)
            return 0
        previous = parent.OUTPUT
        parent.OUTPUT = OUTPUT
        try:
            if command == 'oot2-aot-v8-write-cache':
                try:
                    from .oot2_pipeline_cache import receive_cache
                except ImportError:
                    from oot2_pipeline_cache import receive_cache
                receive_cache(parent, cache)
            elif command == 'oot2-aot-v8-write-log': parent.receive_file('oot2-aot-v8-private.log', 32 << 20)
            else:
                name = 'ZeldaOcarinaOfTime-v8-aot-slim.ipa'
                parent.receive_file(name, 16 << 30)
                prefix = inspect_ipa(OUTPUT / name)
                import zipfile
                with zipfile.ZipFile(OUTPUT / name) as z:
                    z.getinfo(prefix + 'pso/' + GPU + '.mtl4a')
                try:
                    from .oot2_local_bundle import bundle
                except ImportError:
                    from oot2_local_bundle import bundle
                stats = bundle(OUTPUT / name,
                               ROOT / 'local-bundle-v6/extract/v131072/RomFS.img',
                               ROOT / 'local-bundle-v6/romfs-manifest.json',
                               OUTPUT / 'ZeldaOcarinaOfTime-ipad-v8-aot-livecontainer.ipa', expected_chain=CHAIN)
                (OUTPUT / 'ipad-v8-aot-local-bundle-result.json').write_text(json.dumps(stats, indent=2) + '\n')
                print('OOT2_AOT_LOCAL_BUNDLE_OK', stats['ipa_bytes'])
        finally:
            parent.OUTPUT = previous
        return 0
    if command == "oot2-diagnose-v1":
        return diagnose()
    if command == "oot2-probe-v1":
        nup_file()
        print("OOT2_GATEWAY_V1")
        return 0
    if command == "oot2-release-preflight-v1":
        print("OOT2_RELEASE_READY_V1", release_identity(nup_file()))
        return 0
    if command == "oot2-manifest-v1":
        size, base, selected, count = inspect(nup_file())
        print(f"{TITLE:016X}", f"v{VERSION}", size, base, selected, count)
        return 0
    if command == "oot2-space-v1":
        path = nup_file()
        # Numeric-only reply, no filenames, path disclosure or game payload.
        print("OOT2_SPACE_V1", path.stat().st_size, selected_romfs_bytes(path))
        return 0
    if command == "oot2-read-nup":
        parent.send_file(nup_file())
        return 0
    if command in ("oot2-read-metal-snapshot-v1", "oot2-metal-snapshot-info-v1", "oot2-read-resume-v5", "oot2-resume-v5-info", "oot2-read-resume-v6", "oot2-resume-v6-info", "oot2-read-resume-v8", "oot2-resume-v8-info", "oot2-read-resume-v9", "oot2-resume-v9-info", "oot2-read-resume-v11", "oot2-resume-v11-info"):
        try:
            from .oot2_cache_snapshot import snapshot
        except ImportError:
            from oot2_cache_snapshot import snapshot
        resume = ("v11" if command in ("oot2-read-resume-v11", "oot2-resume-v11-info") else
                  "v9" if command in ("oot2-read-resume-v9", "oot2-resume-v9-info") else
                  "v8" if command in ("oot2-read-resume-v8", "oot2-resume-v8-info") else
                  "v6" if command in ("oot2-read-resume-v6", "oot2-resume-v6-info") else
                  "v5" if command in ("oot2-read-resume-v5", "oot2-resume-v5-info") else None)
        archive, stats = (snapshot(ROOT / ("cache-resume-" + resume), ROOT / ("cache-transfer-resume-" + resume), translations=True)
                          if resume else snapshot(CACHE, ROOT / "cache-transfer"))
        if command in ("oot2-metal-snapshot-info-v1", "oot2-resume-v5-info", "oot2-resume-v6-info", "oot2-resume-v8-info", "oot2-resume-v9-info", "oot2-resume-v11-info"):
            print("OOT2_METAL_SNAPSHOT_V1", archive.stat().st_size,
                  stats["sqlite_bytes"], stats["entries"])
        else:
            parent.send_file(archive)
        return 0
    if command in ("oot2-local-bundle-v6-ready", "oot2-local-bundle-v7-ready", "oot2-local-bundle-v8-ready"):
        try:
            from .oot2_local_bundle import identity, regular
        except ImportError:
            from oot2_local_bundle import identity, regular
        image = ROOT / "local-bundle-v6/extract/v131072/RomFS.img"
        meta = ROOT / "local-bundle-v6/romfs-manifest.json"
        regular(image); regular(meta)
        data = json.loads(meta.read_text())
        if data['source_identity'] != release_identity(nup_file()) or list(identity(image)) != data['identity']:
            raise ValueError('local bundle input identity')
        print('OOT2_LOCAL_BUNDLE_READY_' + command.rsplit('-', 2)[1].upper(), image.stat().st_size)
        return 0
    previous = parent.CACHE, parent.CONFLICTS, parent.OUTPUT
    try:
        parent.CACHE, parent.CONFLICTS, parent.OUTPUT = CACHE, CONFLICTS, OUTPUT
        if command == "oot2-read-cache":
            parent.read_cache()
        elif command == "oot2-write-cache":
            parent.write_cache()
        elif command in ("oot2-write-slim-v6", "oot2-write-slim-v7", "oot2-write-slim-v8"):
            version = command.rsplit("-", 1)[1]
            filename = "ZeldaOcarinaOfTime-" + version + "-slim.ipa"
            parent.receive_file(filename, 8 * 1024**3)
            try:
                from .oot2_local_bundle import bundle
            except ImportError:
                from oot2_local_bundle import bundle
            chains = {"v7": "bc8830d4ba5a", "v8": "d24f05cf9d78"}
            args = {"expected_chain": chains[version]} if version in chains else {}
            stats = bundle(OUTPUT / filename,
                           ROOT / "local-bundle-v6/extract/v131072/RomFS.img",
                           ROOT / "local-bundle-v6/romfs-manifest.json",
                           OUTPUT / "ZeldaOcarinaOfTime.ipa", **args)
            (OUTPUT / ("ipad-" + version + "-local-bundle-result.json")).write_text(json.dumps(stats, indent=2) + "\n")
            print("OOT2_LOCAL_BUNDLE_OK", stats["ipa_bytes"])
        elif command == "oot2-write-ipa":
            parent.receive_file("ZeldaOcarinaOfTime.ipa", 50 * 1024**3)
        elif command == "oot2-write-log":
            parent.receive_file("oot2-build.log", 32 * 1024**2)
        elif command in ("oot2-write-host-kit-v1", "oot2-write-host-kit-v5", "oot2-write-host-kit-v6", "oot2-write-host-kit-v7", "oot2-write-host-kit-v8"):
            filename = ("OOT2HostKit-v8.tar.zst" if command.endswith("-v8") else "OOT2HostKit-v7.tar.zst" if command.endswith("-v7") else "OOT2HostKit-v6.tar.zst" if command.endswith("-v6") else "OOT2HostKit-v5.tar.zst" if command.endswith("-v5") else "OOT2HostKit-v4.tar.zst")
            parent.receive_file(filename, 1 * 1024**3)
        else:
            return 126
        return 0
    finally:
        parent.CACHE, parent.CONFLICTS, parent.OUTPUT = previous
