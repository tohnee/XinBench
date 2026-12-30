"""Snapshot selected native third-party tasks and check their lock. Local evaluation only."""
from pathlib import Path
import json,hashlib,zipfile,sys
base=Path(__file__).resolve().parent
root=base.parents[1]; db=root/'dram-bench'
anchors=json.loads((base.parent/'original/source-lock.json').read_text())
def digest(b):return hashlib.sha256(b).hexdigest()
def sources():
    for k,h in anchors['local_files'].items():
        if not k.startswith('vault/v3/si/'):continue
        p=db/k
        assert not p.is_symlink() and digest(p.read_bytes())==h,k
        yield 'SiliconBench/'+k.split('vault/v3/si/')[1],p
    for a in ['README.md','dataset.toml','TASKS_INDEX.md']:yield 'SiliconBench/'+a,db/'vault/v3/si'/a
    ic=db/'vault/v3/icdata'
    for case in ['cell_6t','sense_amp','write_driver']:
        for f in (ic/'tasks/freepdk45/OpenRAM/cases'/case).rglob('*'):
            if f.is_file() and f.name!='.DS_Store':
                assert not f.is_symlink()
                yield 'ICLayout/'+f.relative_to(ic).as_posix(),f
    yield 'ICLayout/README.md',ic/'README.md'
    yield 'ICLayout/tasks/freepdk45/pdk.toml',base.parent/'layout/pdk.toml'
    yield 'ICLayout/evaluator.tgz',db/'vault/v3/ic.tgz'
    yield 'sources/tasks.csv',root/'output/Memory-Landscape-20261229/tasks.csv'
    yield 'sources/catalog.csv',root/'output/Memory-Landscape-20261229/catalog.csv'
def run(build=False):
    p=base/'inputs.zip'
    if build:
        with zipfile.ZipFile(p,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=2) as w:
            for name,path in sources():
                info=zipfile.ZipInfo(name,(2026,12,30,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
                attr=0o755 if path.stat().st_mode&0o111 else 0o644
                info.external_attr=attr<<16
                w.writestr(info,path.read_bytes(),compresslevel=2)
    with zipfile.ZipFile(p) as z:
        names=z.namelist();assert len(names)==len(set(names))
        for name in names:
            assert not Path(name).is_absolute() and '..' not in Path(name).parts
            if name.startswith('SiliconBench/tasks/'):
                k='vault/v3/si/'+name.split('/',1)[1]
                assert digest(z.read(name))==anchors['local_files'][k]
        expected=sum(k.startswith('vault/v3/si/') for k in anchors['local_files'])
        assert len([n for n in names if n.startswith('SiliconBench/tasks/')])==expected
        assert digest(z.read('sources/tasks.csv'))==anchors['source_list_sha256']
        assert z.testzip() is None
        print('validated',len(names),expected,digest(p.read_bytes()))
if __name__=='__main__':run('--build' in sys.argv)
