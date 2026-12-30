"""XinBench flat JSON to GDSII. Local, original ICLayout report readers and OpenRAM decks."""
import argparse, collections, hashlib, json, os, runpy, shutil, subprocess, sys, tempfile, tomllib
from pathlib import Path

HERE=Path(__file__).resolve().parent
DB=HERE.parents[1]/'dram-bench'
CASES=DB/'vault/v3/icdata/tasks/freepdk45/OpenRAM/cases'
RUNNER=DB/'vault/v7/ic/benchmarking/eda/_scripts/klayout_runner.py'
PYTHON=DB/'.venv/bin/python'
RULE_HASH={'drc':'67c0f801fb219d4a761cc458749c4b61cc50258f4adfc49fbcd036d60c3ea596',
           'lvs':'42c3e4ea22e2924b1e9cabffc8fe5606df88b702c4e97c3dd4af3f17aa09f8e2'}
CASE_HASH={'cell_6t':'10bcbea3238ea99a97b1dc5bc51b28383f6e14db8544f717041469c545d6decd',
           'sense_amp':'8f8d4dfc174b7c7ebf7ad51d83d8dca4c193c9c701304f4e415b0931737ecaae',
           'write_driver':'e0d4a1ae8a941260611d660197ea3b52bf6d6e4d113323888b6e8fc899676c1f'}
def check(b,msg):
    if not b:raise ValueError(msg)
def digest(b):return hashlib.sha256(b).hexdigest()
def locked(path,h):
    b=path.read_bytes()
    if digest(b)!=h:raise RuntimeError(f'{path.name}: upstream content mismatch')
    return b
def object_pairs(pairs):
    d=dict(pairs)
    check(len(d)==len(pairs),'duplicate JSON key')
    return d
def reject(s):raise ValueError('non-integer or non-finite JSON number')
def parse(payload):
    d=json.loads(payload.decode('utf-8'),object_pairs_hook=object_pairs,parse_constant=reject,parse_float=reject)
    check(type(d)==dict and set(d)=={'rects','labels'},'expected only rects and labels')
    for key,n in [('rects',5),('labels',4)]:
        check(type(d[key])==list,key+' must be an array')
        for j,v in enumerate(d[key]):
            err=f'{key}[{j}]'
            check(type(v)==list and len(v)==n,err+' has incorrect arity')
            coords=v if n==5 else v[:-1]
            check(all(type(t)==int for t in coords),err+' needs integer layer and coordinates')
            check(all(-(2**30)<=t<2**30 for t in coords[1:]),err+' coordinate not representable at 0.5 nm DBU')
            check(1<=v[0]<=29,err+' layer outside 1..29')
            if key=='rects':check(v[1]<v[3] and v[2]<v[4],err+' nonpositive rectangle')
            else:
                check(v[0] in range(9,30,2),err+' label not on poly or metal')
                check(type(v[-1])==str and 1<=len(v[-1])<=512 and v[-1].isascii() and v[-1].isprintable(),err+' invalid GDS text')
    return d
def make_gds(db,top,d,output):
    ly=db.Layout();ly.dbu=0.0005
    cell=ly.create_cell(top)
    for l,x,y,u,v in d['rects']:cell.shapes(ly.layer(l,0)).insert(db.Box(2*x,2*y,2*u,2*v))
    for l,x,y,label in d['labels']:cell.shapes(ly.layer(l,0)).insert(db.Text(label,db.Trans(2*x,2*y)))
    options=db.SaveLayoutOptions()
    options.gds2_write_timestamps=False
    ly.write(str(output),options)
    reread=db.Layout(); reread.read(str(output))
    check(abs(reread.dbu-ly.dbu)<1e-12 and reread.top_cell().name==top,'GDS roundtrip DBU or top mismatch')
    actual=collections.Counter()
    for i in reread.layer_indexes():
        info=reread.get_info(i);check(info.datatype==0,'unexpected layer datatype')
        for s in reread.top_cell().shapes(i).each():
            if s.is_text():
                actual[(info.layer,s.text.x,s.text.y,s.text.string)]+=1
            else:
                check(s.is_box(),'GDS roundtrip non-rectangle')
                b=s.box;actual[(info.layer,b.left,b.bottom,b.right,b.top)]+=1
    want=collections.Counter((l,2*x,2*y,2*u,2*v) for l,x,y,u,v in d['rects'])
    want.update((l,2*x,2*y,n) for l,x,y,n in d['labels'])
    check(actual==want,'GDS roundtrip changed geometry or labels')
def verdict(status,reason='',details=None):return dict(status=status,reason=reason,details=details or {})
def binary():
    choices=[os.environ.get('XIN_KLAYOUT'),shutil.which('klayout'),'/Applications/KLayout/klayout.app/Contents/MacOS/klayout']
    choices.extend(HERE.glob('.tool/app/**/Contents/MacOS/klayout'))
    return next((str(Path(p).resolve()) for p in choices if p and Path(p).is_file() and os.access(p,os.X_OK)),None)
def tool_environment(wd):
    home=wd/'home'
    home.mkdir(exist_ok=True)
    env=dict(os.environ,KLAYOUT_HOME=str(home),QT_QPA_PLATFORM='offscreen',PYTHONDONTWRITEBYTECODE='1')
    for key in ('KLAYOUT_PATH','PYTHONPATH','PYTHONHOME','RUBYOPT','RUBYLIB'):env.pop(key,None)
    return env
def physical(mode,exe,reader,pdk,top,base,reference):
    if not exe:return verdict('unjudged','KLayout CLI with Ruby DRC/LVS DSL unavailable')
    wd=base/mode
    wd.mkdir()
    rules=HERE/'resource'/(mode+'.ly'+mode)
    locked(rules,RULE_HASH[mode])
    settings=pdk['backends']['openram-'+mode]['settings']
    check(settings['check']==mode and settings['support']=='openram-physical','unexpected profile')
    config=dict(top_cell=top,subcircuit=top,variables={},waivers=[],required_categories=settings.get('required_categories',[]))
    # Unmodified XML DSL and the upstream completion marker. Only local resource paths.
    suffix='\nFile.write("complete.txt", "complete\\n")\n'
    if mode=='lvs':
        suffix='\nrequire "json"\nFile.write("layer-map.json", JSON.generate({"metal1" => lvs_data.layer_name(lvs_data.layer_of(metal1.data))}))\n'+suffix
    (wd/'check.rb').write_text('macro = RBA::Macro.new('+json.dumps(str(rules))+')\nmacro.text += '+json.dumps(suffix)+'\nraise "macro error" unless macro.run == 0\n')
    variables={'input':str(base/'layout.gds'),'topcell':top,'log':str(wd/'deck.log')}
    if mode=='drc':variables.update(output=str(wd/'report.db'),report=str(wd/'report.db'))
    else:
        # The transport already emits exactly one flat top, no SREF or AREF.
        variables.update(schematic=str(reference),target_netlist=str(wd/'extracted.spice'))
    command=[exe,'-b','-r',str(wd/'check.rb')]
    for k,v in variables.items():command.extend(['-rd',f'{k}={v}'])
    env=tool_environment(wd)
    with (wd/'tool.log').open('wb') as log:
        r=subprocess.run(command,cwd=wd,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,env=env,timeout=settings['timeout_seconds'])
    if mode=='lvs':
        # report_lvs resolves the relative filename against the input GDS
        # directory on macOS. The official container puts both in /workspace.
        reports=[p/settings['default_report'] for p in (wd,base) if (p/settings['default_report']).is_file()]
        if len(reports)==1:reports[0].replace(wd/'report.db')
    if r.returncode or not (wd/'complete.txt').exists() or (wd/'complete.txt').read_text()!='complete\n' or not (wd/'report.db').is_file() or not (wd/'report.db').stat().st_size:
        return verdict('error','KLayout did not produce a complete native report',dict(exit_code=r.returncode))
    old=Path.cwd()
    try:
        os.chdir(wd)
        status,reason,details=reader[mode](config)
    finally:os.chdir(old)
    details.update(report_sha256=digest((wd/'report.db').read_bytes()),deck_sha256=RULE_HASH[mode])
    return verdict(status,reason,details)
def geometry(config,base,native):
    original=RUNNER.with_name('geometry_runner.py')
    locked(original,'aeb27d2303d9544a223dd558b64a8567d43e9f3569633780fb06160720ab2653')
    # Load the unmodified inspector. Only bounding-box rules permit native_lvs=False.
    old=Path.cwd()
    sys.path.insert(0,str(original.parent))
    try:
        os.chdir(base)
        if native:shutil.copy(base/'lvs/report.db',base/'lvs.db')
        status,msg,detail,measurements=runpy.run_path(str(original))['inspect'](dict(config,native_lvs=native))
        return verdict(status,msg,dict(native_lvs=native,constraints=detail,measurements=measurements))
    finally:
        os.chdir(old)
        sys.path.pop(0)
def evaluate(q,raw,base):
    top=q['top']
    case=tomllib.loads(locked(CASES/top/'case.toml',CASE_HASH[top]).decode())
    check(case['id']==q['id'] and case['task']['output']['top_cell']==top,'case mismatch')
    pdk=tomllib.loads(locked(HERE/'pdk.toml','742a50ec359f9e94a045dd7d38fa0c1312f38b8a415fb1b59b91eb28f1468700').decode())
    spec=case['task']['inputs']['netlist']
    reference=CASES/top/spec['path'];locked(reference,spec['sha256'])
    q['inputs']=dict(case_sha256=CASE_HASH[top],netlist_sha256=spec['sha256'],
                     pdk_sha256=digest((HERE/'pdk.toml').read_bytes()),decks=RULE_HASH,
                     source=pdk['profiles']['openram-physical']['source'])
    try:d=parse(raw)
    except (ValueError,RecursionError,UnicodeError) as err:
        q.update(status='failed',reason='invalid transport: '+str(err),transport='failed',transport_score=0)
        return
    q.update(transport='passed',rects=len(d['rects']),labels=len(d['labels']))
    from klayout import db
    q['klayout_db']=db.__version__
    locked(RUNNER,'f57fe15a03f3c8dfab6f16d8eeb9a34a61fafeabb3b128435f1001f6f2483486')
    reader=runpy.run_path(str(RUNNER))
    gds=base/'layout.gds'
    make_gds(db,top,d,gds)
    q.update(converted=True,gds_sha256=digest(gds.read_bytes()),size=gds.stat().st_size,dbu_nm=0.5)
    shutil.copy(gds,base/'candidate.gds')
    old=Path.cwd()
    try:
        os.chdir(base)
        reason=reader['artifact'](dict(top_cell=top,max_bytes=case['task']['output']['max_bytes']))
    finally:os.chdir(old)
    q['artifact']=verdict('failed' if reason else 'passed',reason)
    if reason:q.update(status='failed',score=0,reason=reason);return
    outline=next(o for o in case['task']['constraints']['hard'] if o['id']=='outline')
    check(outline['type']=='bbox_max' and {tuple(k) for k in outline['functional_layers']}=={(n,0) for n in range(1,30)},'unexpected bbox profile')
    rows=d['rects']
    w=max(r[3] for r in rows)-min(r[1] for r in rows);h=max(r[4] for r in rows)-min(r[2] for r in rows)
    good=w<=1000*outline['max_width_um'] and h<=1000*outline['max_height_um']
    q['outline']=verdict('passed' if good else 'failed','' if good else 'bbox exceeds hard limit',dict(width_nm=w,height_nm=h,area_um2=w*h/1e6))
    config=dict(top_cell=top,subcircuit=top,constraints=case['task']['constraints'],max_bytes=case['task']['output']['max_bytes'])
    q['outline']['upstream_bbox_probe']=geometry(config,base,False)
    check(q['outline']['status']==q['outline']['upstream_bbox_probe']['status'],'bbox checks disagree')
    q['grid_diagnostic_only']=dict(rectangles_with_non_grid_coordinate=sum(any(v%5 for v in r[1:]) for r in rows),grid_nm=2.5)
    exe=binary()
    if exe:
        q['klayout_cli_sha256']=digest(Path(exe).read_bytes())
        try:q['klayout_cli']=subprocess.check_output([exe,'-b','-v'],cwd=base,env=tool_environment(base),stderr=subprocess.STDOUT,timeout=20,text=True).strip()[:300]
        except Exception as e:q['version_error']=str(e)
    for mode in ('drc','lvs'):
        try:q[mode]=physical(mode,exe,reader,pdk,top,base,reference)
        except Exception as e:q[mode]=verdict('error',type(e).__name__+': '+str(e))
    if all(q[m]['status']=='passed' for m in ('drc','lvs')):
        q['geometry']=geometry(config,base,True)
    failures=[k for k in ('artifact','outline','drc','lvs','geometry') if q[k]['status']=='failed']
    if failures:q.update(status='failed',score=0,reason='Rejected by '+', '.join(failures))
    else:q.update(status='unjudged',reason='Post-layout RC and electrical evaluation not completed')
def main():
    ap=argparse.ArgumentParser();ap.add_argument('id',choices=['freepdk45.OpenRAM.'+s for s in CASE_HASH]);ap.add_argument('answer',type=Path);ap.add_argument('directory',type=Path)
    args=ap.parse_args();output=args.directory.resolve();output.mkdir(exist_ok=True,parents=True)
    raw=args.answer.read_bytes()
    q=dict(id=args.id,top=args.id.rsplit('.',1)[1],converted=False,status='unjudged',transport='unjudged',score=None,answer_sha256=digest(raw))
    for k in ['artifact','outline','drc','lvs','geometry','extraction','electrical']:q[k]=verdict('unjudged','not run')
    with tempfile.TemporaryDirectory(dir=output) as work:
        base=Path(work)
        try:evaluate(q,raw,base)
        except Exception as e:q.update(status='error',reason=type(e).__name__+': '+str(e))
        for name in ('layout.gds','drc','lvs'):
            p=base/name
            if not p.exists():continue
            if p.is_dir():
                for item in p.iterdir():
                    if item.is_file():
                        (output/name).mkdir(exist_ok=True)
                        item.replace(output/name/item.name)
            else:p.replace(output/name)
        (base/'validation.json').write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n')
        (base/'validation.json').replace(output/'validation.json')
    print(json.dumps({k:q[k] for k in ('id','converted','status','score','reason')},ensure_ascii=False))
if __name__=='__main__':
    if not sys.flags.isolated and PYTHON.is_file():
        os.execv(str(PYTHON),[str(PYTHON),'-I','-B',str(Path(__file__).resolve()),*sys.argv[1:]])
    main()
