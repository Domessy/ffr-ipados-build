#!/usr/bin/env python3
"""Strict wrapper of the official offline IPA exporter and bundle format."""
from concurrent.futures import ThreadPoolExecutor
import collections,copy,gzip,hashlib,io,json,os,re,shutil,struct,subprocess,sys,time,zipfile
from pathlib import Path
try:
    from .oot2_prepare_ipad_v27 import PIN,CHAIN,TITLE,recipe
    from .oot2_ipad_aot import base_archive_names,inspect_ipa,digest
    from .oot2_v27_profile import validate_shader_map
    from .oot2_v27_seed import build_parser, select_seed
    from .oot2_local_bundle import validate_zip_headers,extra_fields
except ImportError:
    from oot2_prepare_ipad_v27 import PIN,CHAIN,TITLE,recipe
    from oot2_ipad_aot import base_archive_names,inspect_ipa,digest
    from oot2_v27_profile import validate_shader_map
    from oot2_v27_seed import build_parser, select_seed
    from oot2_local_bundle import validate_zip_headers,extra_fields
GPU='applegpu_g17g'
# The pinned upstream list is 94,039,274 bytes after inflation, before
# filtering it down to this game's version. Keep both reads bounded.
MAX_EXPANDED_SEED_BYTES = 96 << 20
BIAS_METALLIB = 'oot2-host-bias-clamp.metallib'
BIAS_FUNCTIONS = (b'bc_fs_greater', b'bc_fs_less', b'bc_fs_any')
MAX_HOST_BYTES = 192 << 20


def embedded_bias_library(host):
    """Recover the original iOS metallib from the host's read-only data."""
    if not host.startswith(bytes.fromhex('cffaedfe0c000001')):
        raise ValueError('v27 host must be an arm64 Mach-O')
    tags = tuple(b'NAME' + struct.pack('<H', len(name) + 1) + name + b'\0'
                 for name in BIAS_FUNCTIONS)
    found = None
    for match in re.finditer(b'MTLB', host):
        start = match.start()
        if start + 88 > len(host):
            continue
        size, functions, _, metadata = struct.unpack_from('<QQQQ', host, start + 16)
        if not (88 <= functions and functions + 4 <= metadata <= size <= 1 << 20
                and start + size <= len(host)):
            continue
        if struct.unpack_from('<I', host, start + functions)[0] != len(tags):
            continue
        entries = host[start + functions + 4:start + metadata]
        if all(tag in entries for tag in tags):
            if found is not None:
                raise ValueError('v27 ambiguous embedded iOS bias metallib')
            found = host[start:start + size]
    if found is None:
        raise ValueError('v27 checkpoint lacks the compiled iOS bias metallib')
    return found


def validate_bias_coverage(coverage, profile):
    if coverage.get('bias_clamp_render_rows') != profile['bias_clamp_render_rows']:
        raise ValueError('v27 unexpected bias_clamp_render_rows')

def counts(text):return dict(collections.Counter(l.split('\t',1)[0] for l in text.splitlines() if l and not l.startswith('#')))
def read_seed(archive, prefix):
    # The profile pin identifies one deterministic upstream gzip stream.
    with archive.open(prefix + 'dm/pso_manifest.tsv.gz') as packed:
        raw = packed.read(8 << 20)
        if packed.read(1):
            raise ValueError('v27 compressed seed exceeds bound')
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
        text = stream.read(MAX_EXPANDED_SEED_BYTES)
        if stream.read(1):
            raise ValueError('v27 expanded seed exceeds bound')
    return text.decode('utf-8'), hashlib.sha256(raw).hexdigest()

def stamp(text):return dict(l.split('\t',1) for l in text.splitlines() if '\t' in l)
def install_indexes(scripts,bundle):
    for archive in Path(bundle).glob(GPU+'-prewarm-*.mtl4a'):
        part=archive.name[len(GPU+'-'):].replace('.mtl4a','.keys')
        raw=(Path(scripts)/part).read_bytes()
        if len(raw)<16 or raw[:8]!=b'DMPSOIX2':raise ValueError('v27 native descriptor index missing')
        complete,n=struct.unpack_from('<II',raw,8)
        if complete!=1 or n<1 or len(raw)!=16+8*n:raise ValueError('v27 native descriptor index incomplete')
        shutil.copyfile(Path(scripts)/part,archive.with_suffix('.keys'))
def metadata_coverage(report,seed,archives):
    try:
        from .oot2_fullwarm import validate_render_coverage, validate_mesh_coverage
    except ImportError:
        from oot2_fullwarm import validate_render_coverage, validate_mesh_coverage
    c=report['coverage'];validate_render_coverage(c);validate_mesh_coverage(c)
    validate_bias_coverage(c, json.loads(Path(__file__).with_name('oot2_ipad_v27_manifest.json').read_text()))
    if (report['chain'],report['gpu'],report['platform'])!=(CHAIN,GPU,'ios'):raise ValueError('v27 metadata identity')
    if (c['render_rows'],c['mesh_rows'])!=(seed['R'],seed['M']) or c['failed_tasks'] or c.get('stale_keys',0) or c['periods']!=len(archives) or set(report['archives'])!=set(archives) or c['pipeline_creation_used'] is not False or c['new_shaders_compiled'] is not False:raise ValueError('v27 metadata coverage')
def validate_base_indexes(names, read_index, archive_size, *, required):
    base = base_archive_names(names, GPU)
    for name in base:
        key = name[:-6]+'.keys'
        if len(base) == 1 and not required and key not in names:
            continue
        if key not in names or archive_size(name) < 32:
            raise ValueError('v27 base archive or index missing')
        raw = read_index(key)
        if len(raw) < 16 or raw[:8] != b'DMPSOIX3':
            raise ValueError('v27 base index version')
        complete, count = struct.unpack_from('<II', raw, 8)
        if complete != 1 or not count or len(raw) != 16+8*count:
            raise ValueError('v27 incomplete base index')
    return base


def official_bundle(folder,seed,*, restored=False):
    folder=Path(folder);archives=sorted(folder.glob(GPU+'-prewarm-*.mtl4a'))
    if not archives:raise ValueError('v27 prewarm archives missing')
    s=stamp((folder/'prewarm.tsv').read_text())
    metadata=(folder/'fullwarm.json').is_file()
    validate_base_indexes({p.name for p in folder.iterdir()}, lambda n: (folder/n).read_bytes(),
                          lambda n: (folder/n).stat().st_size, required=metadata)
    if metadata:metadata_coverage(json.loads((folder/'fullwarm.json').read_text()),seed,[p.name for p in archives])
    if s.get('chain')!=CHAIN or int(s.get('files',0))!=len(archives) or int(s.get('lines',0))!=seed['R']+seed['M']:raise ValueError('v27 prewarm stamp coverage')
    if CHAIN not in (folder/'prebuilt.tsv').read_text():raise ValueError('v27 base stamp')
    summary=stamp((folder/'archive.tsv').read_text()).get('prewarm','')
    if not metadata and not re.search(r', 0 pipelines left out',summary):raise ValueError('v27 exporter omitted pipelines')
    indexed=0
    for p in archives:
        data=p.with_suffix('.keys').read_bytes()
        if len(data)<16 or data[:8]!=b'DMPSOIX2':raise ValueError('v27 archive index version')
        complete,n=struct.unpack_from('<II',data,8)
        if complete!=1 or n<1 or len(data)!=16+8*n:raise ValueError('v27 incomplete archive index')
        indexed+=n
    if metadata:
        c=json.loads((folder/'fullwarm.json').read_text())['coverage']
        if indexed!=c['emitted_render']+c['emitted_mesh']:raise ValueError('v27 index coverage')
    files={}
    for p in folder.iterdir():
        if restored and p.name == ARCHIVE_RECEIPT: continue
        if p.is_symlink() or not p.is_file() or not re.fullmatch(r'[A-Za-z0-9_.-]{1,180}',p.name):raise ValueError('v27 archive resource')
        files[p.name]={'bytes':p.stat().st_size,'sha256':digest(p)}
    return files,len(archives)
def validate_delivery(path):
    # Final IPAs also carry RomFS; the shared strict ZIP validator covers both layouts.
    validate_zip_headers(path)
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        if len(names)!=len(set(names)):raise ValueError('v27 duplicate member')
        infos=[n for n in names if n.startswith('Payload/') and n.endswith('.app/Info.plist') and n.count('/')==2]
        if len(infos)!=1:raise ValueError('v27 app layout')
        import plistlib
        pre=infos[0][:-10];info=plistlib.loads(z.read(infos[0]))
        import stat
        for item in z.infolist():
            if '..' in Path(item.filename).parts or '\\' in item.filename or item.flag_bits&1 or stat.S_ISLNK(item.external_attr>>16) or not (item.filename.startswith(pre) or (item.is_dir() and pre.startswith(item.filename))):raise ValueError('v27 ZIP path/type')
        if info.get('CFBundleIdentifier')!='org.nxnative.0400486024dec000':raise ValueError('v27 bundle')
        libs=[n for n in names if re.fullmatch(re.escape(pre)+r'msl/b-[0-9a-f]{12}\.img',n)]
        if libs!=[pre+f'msl/b-{CHAIN}.img']:raise ValueError('v27 genuine new chain')
        r=json.loads(z.read(pre+'pso/oot2-v27.json'))
        if (r['chain'],r['source'],r['recipe_sha256'],r['gpu'],r['platform'])!=(CHAIN,PIN,recipe(),GPU,'ios'):raise ValueError('v27 provenance')
        defaults=Path(__file__).with_name('oot2_ipad_v27_defaults.env').read_bytes()
        if z.read(pre+'dm/env.txt')!=defaults:raise ValueError('v27 embedded memory defaults')
        text,seed_hash=read_seed(z,pre);seed=counts(text);expected=json.loads(Path(__file__).with_name('oot2_ipad_v27_manifest.json').read_text())['seed_counts']
        if seed!=expected or seed!=r['seed_counts'] or seed_hash!=r['seed_sha256']:raise ValueError('v27 expanded seed coverage')
        with z.open(pre+info['CFBundleExecutable']) as f:h=hashlib.file_digest(f,'sha256').hexdigest()
        if h!=r['host_sha256']:raise ValueError('v27 host identity')
        keys=set(r['resources']);actual={n[len(pre+'pso/'):] for n in names if n.startswith(pre+'pso/') and not n.endswith('/')}
        if actual!=keys|{'oot2-v27.json'}:raise ValueError('v27 resource set')
        for name,meta in r['resources'].items():
            if not re.fullmatch(r'[A-Za-z0-9_.-]{1,180}',name):raise ValueError('v27 resource name')
            item=z.getinfo(pre+'pso/'+name)
            with z.open(item) as f:h=hashlib.file_digest(f,'sha256').hexdigest()
            if item.file_size!=meta['bytes'] or h!=meta['sha256']:raise ValueError('v27 resource hash')
        s=stamp(z.read(pre+'pso/prewarm.tsv').decode())
        archives=[n for n in keys if re.fullmatch(GPU+r'-prewarm-[0-9]{2,5}\.mtl4a',n)]
        if not archives or s.get('chain')!=CHAIN or int(s.get('lines',0))!=seed['R']+seed['M'] or int(s.get('files',0))!=len(archives) or len(archives)!=r['prewarm_files']:raise ValueError('v27 prewarm coverage')
        if CHAIN not in z.read(pre+'pso/prebuilt.tsv').decode():raise ValueError('v27 base coverage')
        metadata='fullwarm.json' in keys
        validate_base_indexes(keys, lambda n: z.read(pre+'pso/'+n),
                              lambda n: z.getinfo(pre+'pso/'+n).file_size, required=metadata)
        if metadata:
            mr=json.loads(z.read(pre+'pso/fullwarm.json'));metadata_coverage(mr,seed,archives)
            for name,meta in mr['archives'].items():
                if any(meta[k]!=r['resources'][name][k] for k in ('bytes','sha256')):raise ValueError('v27 metadata archive hash')
        indexed=0
        for n in archives:
            raw=z.read(pre+'pso/'+n[:-6]+'.keys')
            if len(raw)<16 or raw[:8]!=b'DMPSOIX2':raise ValueError('v27 keys')
            complete,count=struct.unpack_from('<II',raw,8)
            if complete!=1 or count<1 or len(raw)!=16+8*count:raise ValueError('v27 incomplete index')
            indexed+=count
        if metadata and indexed!=mr['coverage']['emitted_render']+mr['coverage']['emitted_mesh']:raise ValueError('v27 index coverage')
        if not metadata and not re.search(r', 0 pipelines left out',stamp(z.read(pre+'pso/archive.tsv').decode()).get('prewarm','')):raise ValueError('v27 omissions')
        return r

ARCHIVE_CHECKPOINT = 'v27-metal-archives.zip'
ARCHIVE_LIMIT = 24 << 30
ARCHIVE_RECEIPT = 'oot2-v27.json'
ARCHIVE_SSH = ('ssh', '-o', 'ConnectTimeout=20', '-o', 'ServerAliveInterval=30',
               '-o', 'ServerAliveCountMax=6', 'ffr-cachyos')


def archive_checkpoint_files(z):
    import stat

    entries = z.infolist()
    if not 1 <= len(entries) <= 1024:
        raise ValueError('v27 archive checkpoint file count')
    names = {p.filename for p in entries}
    if len(names) != len(entries) or ARCHIVE_RECEIPT not in names:
        raise ValueError('v27 archive checkpoint file set')
    for item in entries:
        if (not re.fullmatch(r'[A-Za-z0-9_-][A-Za-z0-9_.-]{0,179}', item.filename)
                or item.flag_bits & 1 or stat.S_ISLNK(item.external_attr >> 16)
                or item.compress_type != zipfile.ZIP_STORED):
            raise ValueError('v27 archive checkpoint member')
    if z.getinfo(ARCHIVE_RECEIPT).file_size > 1 << 20:
        raise ValueError('v27 archive checkpoint receipt size')
    report = json.loads(z.read(ARCHIVE_RECEIPT))
    expected = report['resources']
    if (report['chain'], report['source'], report['recipe_sha256'], report['gpu'], report['platform']) != (
        CHAIN, PIN, recipe(), GPU, 'ios',
    ) or not re.fullmatch(r'[0-9a-f]{64}', report['checkpoint_sha256']):
        raise ValueError('v27 archive checkpoint identity')
    if set(expected) | {ARCHIVE_RECEIPT} != names or ARCHIVE_RECEIPT in expected:
        raise ValueError('v27 archive checkpoint resource set')
    for name, info in expected.items():
        if z.getinfo(name).file_size != info['bytes'] or not re.fullmatch(r'[0-9a-f]{64}', info['sha256']):
            raise ValueError('v27 archive checkpoint member size or digest')
    return report


def publish_archive_checkpoint(bundle, archive):
    with zipfile.ZipFile(archive, 'x', allowZip64=True) as z:
        for path in sorted(bundle.iterdir()):
            z.write(path, path.name)
    if archive.stat().st_size > ARCHIVE_LIMIT:
        raise ValueError('v27 archive checkpoint too large')
    with archive.open('rb') as f:
        subprocess.run([*ARCHIVE_SSH, 'oot2-write-metal-archives-v27'], stdin=f, check=True)
    archive.unlink()
    print('V27 verified Metal archives saved on CachyOS.', flush=True)


def restore_archive_checkpoint(work, bundle, receipt):
    info = subprocess.check_output([*ARCHIVE_SSH, 'oot2-metal-archives-v27-info'], text=True).split()
    if info == ['OOT2_V27_METAL_ARCHIVES_EMPTY']:
        return False
    if len(info) != 4 or info[0] != 'OOT2_V27_METAL_ARCHIVES_V1':
        raise ValueError('v27 archive checkpoint advertisement')
    _, length, digest_sha, input_sha = info
    if input_sha != receipt['checkpoint_sha256']:
        return False
    if (not length.isdecimal() or not 0 < int(length) <= ARCHIVE_LIMIT
            or not re.fullmatch(r'[0-9a-f]{64}', digest_sha)):
        raise ValueError('v27 archive checkpoint advertisement bounds')
    try:
        from .oot2_transfer import transfer
    except ImportError:
        from oot2_transfer import transfer

    archive = work.parent/'oot2-v27'/ARCHIVE_CHECKPOINT
    transfer('v27-metal-archives', int(length), archive)
    if digest(archive) != digest_sha:
        raise ValueError('v27 archive checkpoint ZIP digest')
    with zipfile.ZipFile(archive) as z:
        report = archive_checkpoint_files(z)
        if any(report.get(k) != v for k, v in receipt.items()):
            raise ValueError('v27 archive checkpoint provenance')
        bundle.mkdir()
        for item in z.infolist():
            with z.open(item) as source, (bundle/item.filename).open('xb') as destination:
                shutil.copyfileobj(source, destination, 8 << 20)
    resources, count = official_bundle(bundle, report['seed_counts'], restored=True)
    if resources != report['resources'] or count != report['prewarm_files']:
        raise ValueError('v27 archive checkpoint content')
    archive.unlink()
    print('V27 verified Metal archives restored from CachyOS.', flush=True)
    return True


def build(root,slim,work):
    root,slim,work=map(lambda p:Path(p).resolve(),(root,slim,work));work.mkdir(exist_ok=False)
    pre=inspect_ipa(slim,expected_chain=CHAIN,gzip_manifest=True);inputs=work/'inputs';inputs.mkdir()
    with zipfile.ZipFile(slim) as z:
        for name in [f'msl/b-{CHAIN}.img']+['dm/'+n for n in ('shader_pairs.tsv','pso_pairs.tsv','shader_map.tsv','pso_manifest.tsv.gz','c1_full.tsv','cb_extent.tsv')]:
            p=inputs/name;p.parent.mkdir(exist_ok=True,parents=True)
            with z.open(pre+name) as a,p.open('wb') as b:shutil.copyfileobj(a,b,8<<20)
        seed_text,seed_hash=read_seed(z,pre);import plistlib
        exe=pre+plistlib.loads(z.read(pre+'Info.plist'))['CFBundleExecutable']
        with z.open(exe) as f:
            host = f.read(MAX_HOST_BYTES + 1)
        if len(host) > MAX_HOST_BYTES:
            raise ValueError('v27 checkpoint host exceeds bound')
        hostsha = hashlib.sha256(host).hexdigest()
        bias_library = embedded_bias_library(host)
        del host
        (inputs/'msl'/BIAS_METALLIB).write_bytes(bias_library)
        print(f'v27 embedded iOS depth bias library recovered ({len(bias_library)} bytes).', flush=True)
    profile=json.loads(Path(__file__).with_name('oot2_ipad_v27_manifest.json').read_text())
    if seed_hash != profile['registered_profile']['pso_manifest.tsv.gz']:
        raise ValueError('v27 packed prewarm manifest identity')
    expected=profile['seed_counts']
    shader_keys = validate_shader_map((inputs/'dm/shader_map.tsv').read_text())
    if counts(seed_text) != profile['upstream_seed_counts']:
        raise ValueError('v27 upstream seed counts')
    selected, seed, skipped, unreconstructable, normalized = select_seed(seed_text, shader_keys, build_parser(root, work/'prewarm-skey'))
    if (seed != expected or skipped != profile['other_version_seed_counts']
            or unreconstructable != profile['unreconstructable_render_rows']
            or normalized != profile['normalized_seed_rows']):
        raise ValueError('v27 prewarm rows do not match the v131072 shader map')
    print(f'v27 prewarm rows for this version: {seed}; other versions: {skipped}; incomplete fragment state: {unreconstructable}; normalized: {normalized}', flush=True)
    seed_path = inputs/'dm/pso_manifest.tsv.gz'
    seed_path.write_bytes(gzip.compress(selected.encode(), mtime=0))
    selected_sha256 = digest(seed_path)
    bundle = work/'bundle'
    remote = os.environ.get('OOT2_V27_KEEP_METAL') == '1'
    receipt = {'chain':CHAIN,'source':PIN,'recipe_sha256':recipe(),'platform':'ios','gpu':GPU,
               'host_sha256':hostsha,'seed_counts':seed,'seed_sha256':selected_sha256,
               'checkpoint_sha256':digest(slim)}
    if not (remote and restore_archive_checkpoint(work, bundle, receipt)):
        # The runtime stays upstream. Only this separate executable exports descriptors
        # without GPU pipeline creation; metal-tt compiles genuine iOS libraries.
        import oot2_ipad_aot as aot,oot2_fullwarm as full
        aot.CHAIN=full.CHAIN=CHAIN
        full.build_exporter(root)
        scripts=work/'descriptors'
        validate_bias_coverage(full.export(root,inputs,scripts,profile=root/f'dm/host/gen/{TITLE}/game_profile.tsv'), profile)
        # These compilers write to separate work directories. Keep at most two
        # render/mesh groups and one base/compute worker active at a time.
        with ThreadPoolExecutor(max_workers=1) as pool:
            base_job = pool.submit(
                aot.compile_archive, root, slim, work/'base', gzip_manifest=True,
                seed_override=seed_path, jobs=1, multipart=True,
            )
            full.compile_lists(root, inputs/f'msl/b-{CHAIN}.img', scripts,
                               work/'full-cache', bundle, link_archives=True, workers=2,
                               embedded_libraries={BIAS_METALLIB: bias_library})
            install_indexes(scripts,bundle)
            base = base_job.result()
        for p in base.iterdir():shutil.copyfile(p,bundle/p.name)
        with (bundle/'prewarm.tsv').open('a') as f:f.write(f"lines\t{seed['R']+seed['M']}\n")
        (work/'official.log').write_text('Metadata-only native export and real iOS metal-tt compilation completed.\n')
        resources,n=official_bundle(bundle,seed)
        report = dict(receipt, prewarm_files=n, resources=resources)
        (bundle/ARCHIVE_RECEIPT).write_text(json.dumps(report,indent=2)+'\n')
        if remote:
            try:
                publish_archive_checkpoint(bundle, work/ARCHIVE_CHECKPOINT)
            except (OSError, subprocess.CalledProcessError):
                (work/ARCHIVE_CHECKPOINT).unlink(missing_ok=True)
                print('V27 archive checkpoint unavailable; proceeding to IPA delivery.', flush=True)
    output=work/'fullwarm.ipa'
    required=slim.stat().st_size+sum(p.stat().st_size for p in bundle.iterdir())+(1<<30)
    if shutil.disk_usage(work).free<required:raise ValueError('v27 final packing disk budget')
    with zipfile.ZipFile(slim) as src,zipfile.ZipFile(output,'w',allowZip64=True) as dst:
        for item in src.infolist():
            if item.filename.startswith(pre+'pso/'):raise ValueError('v27 requires pipeline-free checkpoint')
            target=copy.copy(item);target.extra=b''.join(struct.pack('<HH',k,len(v))+v for k,v in extra_fields(item.extra) if k!=1)
            if item.filename == pre+'dm/pso_manifest.tsv.gz':
                dst.writestr(target, seed_path.read_bytes())
            else:
                with src.open(item) as a,dst.open(target,'w',force_zip64=True) as b:shutil.copyfileobj(a,b,8<<20)
        for p in bundle.iterdir():
            item=zipfile.ZipInfo(pre+'pso/'+p.name);item.external_attr=0o100644<<16;item.compress_type=zipfile.ZIP_STORED
            with p.open('rb') as a,dst.open(item,'w',force_zip64=True) as b:shutil.copyfileobj(a,b,8<<20)
    validate_delivery(output);print('PASS: official v27 expanded prewarm and all archive indexes verified.',flush=True)
def monitored(args):
    root,slim,work=map(Path,args);log=Path(str(work)+'.log');started=time.monotonic()
    with log.open('wb') as out:
        proc=subprocess.Popen([sys.executable,'-u',str(Path(__file__).resolve()),'--worker',*args],stdout=out,stderr=subprocess.STDOUT)
        while True:
            try:rc=proc.wait(timeout=30);break
            except subprocess.TimeoutExpired:
                phase='render/mesh and base/compute' if (work/'base').exists() else 'descriptor export'
                detail=''
                try:
                    progress=json.loads((work/'progress.json').read_text())
                    if all(type(progress[k]) in (int,float) for k in ('completed','total','percent','gib')):
                        detail=f"; R/M={progress['completed']}/{progress['total']} ({progress['percent']}%); R/M output={progress['gib']} GiB"
                except (OSError,ValueError,KeyError):pass
                print(f'V27 offline pipelines: phase={phase}; elapsed={int(time.monotonic()-started)}s; private log={log.stat().st_size} bytes; completed archives={len(list(work.rglob("*.mtl4a")))}'+detail,flush=True)
    if rc:
        base_log = work / 'base/aot-private.log'
        if base_log.is_file():
            with base_log.open('rb') as source, log.open('ab') as destination:
                source.seek(max(0,base_log.stat().st_size - (16 << 20)))
                destination.write(b'\n--- Offline base/compute compiler ---\n')
                shutil.copyfileobj(source,destination)
        raise RuntimeError('v27 offline build failed; detailed diagnostic remains private on CachyOS')
    print('PASS: v27 offline archives and final packed resources validated.',flush=True)
if __name__=='__main__':
    if sys.argv[1:2]==['--worker']:build(*sys.argv[2:])
    else:monitored(sys.argv[1:])
