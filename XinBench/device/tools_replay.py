"""Independent native validation of device tasks. No simulation uses a real storage device."""
import sys, hashlib, argparse, json, subprocess, shutil, re, tarfile, tempfile, ast, itertools
from pathlib import Path
from urllib.request import urlopen
import xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parent
ap=argparse.ArgumentParser()
ap.add_argument('--cache',type=Path,default=Path('/private/tmp/xin-device'))
ap.add_argument('--fetch',action='store_true')
ap.add_argument('--confirm',action='store_true',help='recheck selected design from extra.json against a fresh run')
ap.add_argument('--out',type=Path,default=ROOT/'evidence')
ap.add_argument('mode',choices=['openram','openyield','mqsim','autombist'])
args=ap.parse_args(); out=args.out.resolve();out.mkdir(exist_ok=True,parents=True)
cache=args.cache.resolve(); cache.mkdir(exist_ok=True,parents=True)
manifest=json.loads((ROOT/'tools_sources.json').read_text())|json.loads((ROOT/'sources.json').read_text())
def get(key):
    m=manifest[key]
    p=cache/key
    if not p.exists() and args.fetch:
        b=urlopen(m['url'],timeout=180).read()
        assert hashlib.sha256(b).hexdigest()==m['sha256']
        p.write_bytes(b)
    assert hashlib.sha256(p.read_bytes()).hexdigest()==m['sha256'],key
    return p
def run(cmd,wd=cache,limit=120):
    a=subprocess.run(cmd,cwd=wd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                     stdin=subprocess.DEVNULL,text=True,timeout=limit)
    if a.returncode:print(a.stdout[-2400:]);a.check_returncode()
    return a.stdout
def save(name,d):
    (out/(name+'.json')).write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
    print(name,d,flush=True)
def solution(key):
    return next(x['answer'] for x in json.loads((ROOT/'extra.json').read_text()) if x['id']==key)
def openram():
    source=get('cell').read_text()
    assert source.count('W=135.00n')==2
    stats=[]
    with tempfile.TemporaryDirectory(dir=cache) as d:
        wd=Path(d)
        for corner,vdd,temp in [('nom',1.0,25),('ss',0.9,85),('ff',1.05,0)]:
            for mos in 'NP':shutil.copy(get(corner+mos),wd/(mos+'.inc'))
            for width in (95,115,135,155,175,195,215):
                if args.confirm and abs(width-solution('DEV-OR-03')[1])>20:continue
                net=source.replace('W=135.00n',f'W={width}.00n')
                # Initially Q=0 and Q_bar=VDD. Both bit lines clamped high for read,
                # then BR is low for write-one. No sense amplifier or wire model.
                deck=f"""OpenRAM access ratio sweep
.include N.inc
.include P.inc
{net}
.temp {temp}
Vdd vdd 0 {vdd}
Vbl bl 0 {vdd}
Vbr br 0 PWL(0 {vdd} 490p {vdd} 500p 0)
Vwl wl 0 PWL(0 0 100p 0 110p {vdd} 300p {vdd} 310p 0 600p 0 610p {vdd} 900p {vdd} 910p 0)
X0 bl br wl vdd 0 cell_1rw
.ic v(x0.q)=0 v(x0.q_bar)={vdd}
.tran 0.2p 1.1n uic
.meas tran disturb max v(x0.q) from=100p to=310p
.meas tran keep find v(x0.q) at=450p
.meas tran finalq find v(x0.q) at=1050p
.meas tran write_delay trig v(wl) val={vdd/2} rise=2 targ v(x0.q) val={vdd/2} rise=1 td=600p
.end
"""
                (wd/'cell.sp').write_text(deck)
                log=run(['ngspice','-n','-b','cell.sp'],wd)
                tag=f'openram-{corner}-{width}'
                if args.confirm:(out/('repeat-'+tag+'.log')).write_text(log)
                if width==135 and not args.confirm:
                    (out/(tag+'.log')).write_text(log)
                    (out/(tag+'.sp')).write_text(deck.replace(net,'.include cell'))
                vals={key:float(v) for key,v in re.findall(r'^(disturb|keep|finalq|write_delay)\s*=\s*([-+.0-9eE]+)',log,re.M)}
                assert {'disturb','keep','finalq'}<=vals.keys(),log[-1500:]
                ok=vals['keep']<=0.1*vdd and vals['finalq']>=0.9*vdd and vals.get('write_delay',-1)>0
                stats.append(dict(corner=corner,vdd=vdd,temp=temp,width_nm=width,ok=ok,**vals))
        if args.confirm:
            ref=json.loads((out/'openram.json').read_text())['measurements']
            assert len(stats)==9 and all(m in ref for m in stats)
        save('repeat-openram' if args.confirm else 'openram',dict(version=run(['ngspice','-v']).splitlines()[1],measurements=stats))
def openyield():
    import numpy as np,pandas as pd,yaml
    scope={}
    exec(compile(get('oyspec').read_bytes(),'optimization_spec.py','exec'),scope)
    q=next(v for v in json.loads((ROOT/'items.json').read_text()) if v['id']=='DEV-OY-01')
    t=np.array([[int(x) for x in row.split()] for row in q['prompt'].splitlines() if row and row[0].isdigit()])
    active=t[(t[:,1]<=770)&(t[:,2]<=610)&(t[:,3]>=135)]
    result=active[scope['non_dominated_mask'](active[:,[1,4]]),0].tolist()
    assert q['answer']==[len(active),len(result)]+result
    points=[]
    for j,k in enumerate(('6t','10t')):
        a=pd.read_csv(get(k))
        a=a[(a.status=='ok')&(a.valid_design==True)].iloc[20:28]
        for row,x in a.iterrows():
            points.append([int(row+1),j+1,round(max(x.raw_read_delay,x.raw_write_delay)*1e12),
                round(min(x.read_snm,x.hold_snm,x.write_snm)*1e3),round(x.area_um2/1000)])
    df=pd.DataFrame(points,columns=['row','type','lat','snm','area'])
    constraints=[dict(metric='lat',operator='<=',value=1000),dict(metric='snm',operator='>=',value=140)]
    objectives=[dict(source=x,direction=y) for x,y in [('lat','min'),('snm','max'),('area','min')]]
    df['constraint_valid']=scope['feasible_mask'](df,constraints,enforce_physical_validity=False)
    front=scope['pareto_front_from_evaluations'](df,objectives)
    ids=sorted(int(df.index[(df.row==t.row)&(df.type==t.type)][0])+1 for _,t in front.iterrows())
    idx=min(ids,key=lambda i:(int(df.lat[i-1]+df.area[i-1]-3*df.snm[i-1]),i))
    assert scope['feasible_mask'](df.iloc[[idx-1]],constraints,enforce_physical_validity=False).tolist()==[True]
    if args.confirm:
        assert idx==solution('DEV-OY-03')[3]
        explicit=df.iloc[[idx-1]].copy()
        native=scope['pareto_front_from_evaluations'](explicit,objectives)
        assert len(native)==1
        save('repeat-openyield',dict(winner=idx,metrics=points[idx-1],passes_constraints=True,front_revalidated=ids))
        return
    save('openyield',dict(module='optimization_spec.py',numpy=np.__version__,pandas=pd.__version__,pyyaml=yaml.__version__,oy01_feasible=active[:,0].tolist(),oy01_pareto=result,oy03_points=points,oy03_feasible=df.constraint_valid.tolist(),oy03_front=ids,oy03_winner=idx))
def autombist():
    cmd=[sys.executable,'-B',str(ROOT/'build.py'),'--cache',str(cache)]+(['--fetch'] if args.fetch else [])
    log=run(cmd)
    assert 'DEV-MB-01' in log
    (out/'builder.log').write_text(log)
    save('autombist',dict(version=sys.version,bira=manifest['bira'],types=manifest['btypes'],assertions='analyze + verify_solution + unique exhaustive 2x2 allocation',result=next(l for l in log.splitlines() if l.startswith('DEV-MB-01'))))

if args.mode in ('openram','openyield','autombist'):globals()[args.mode]()
def mqsim():
    archive=get('mq.tar.gz')
    name='MQSim-51f0f2d3fed92d88ef4a0fa61a38024b07bf9d16'
    wd=cache/name
    # The original one-scenario CSV replay emits its complete XML then traps on
    # macOS shutdown. Preserve the unmodified binary's evidence, then run each
    # scenario in a separate process with an explicit exit AFTER collect_results.
    if not wd.exists():
        with tarfile.open(archive,'r:gz') as tf: tf.extractall(cache,filter='data')
    orig=cache/'MQSim.original'
    build=['make','-j4','CC_FLAGS=-std=c++14 -O1']
    if not orig.exists():
        (cache/'make.log').write_text(run(build,wd,1200))
        shutil.copy(wd/'MQSim',orig)
    shutil.copy(cache/'make.log',out/'build-mq.log')
    assert (wd/'ssdconfig.xml').read_bytes()==get('cfg').read_bytes()
    assert (wd/'traces/tpcc-small.trace').read_bytes()==get('tr').read_bytes()
    with tarfile.open(archive,'r:gz') as tf:
        original=tf.extractfile(name+'/src/main.cpp').read().decode()
        for member in tf.getmembers():
            if member.isfile() and '/src/' in member.name and not member.name.endswith('/main.cpp'):
                assert tf.extractfile(member).read()==(cache/member.name).read_bytes()
    main=wd/'src/main.cpp'
    i=original.index('\n',original.index('collect_results(ssd, host,'))
    patched='#include <cstdlib>\n'+original[:i]+'\n\t\tif (io_scenarios->size() == 1) { std::exit(EXIT_SUCCESS); }'+original[i:]
    if main.read_text()!=patched:
        assert main.read_text()==original
        main.write_text(patched)
        (cache/'log-single').write_text(run(build,wd,1200))
    shutil.copy(cache/'log-single',out/'link-mq.log')
    import difflib,gzip
    (out/'mq-exit.patch').write_text(''.join(difflib.unified_diff(original.splitlines(True),patched.splitlines(True),fromfile='a/src/main.cpp',tofile='b/src/main.cpp')))
    def replay(lanes,rate,trace,tag,stock=False):
        cfg=ET.parse(wd/'ssdconfig.xml')
        for key,v in [('Block_No_Per_Plane',128),('PCIe_Lane_Count',lanes),('Channel_Transfer_Rate',rate)]:
            cfg.find('.//'+key).text=str(v)
        wf=ET.parse(wd/'workload.xml').getroot()
        for e in list(wf)[:-1]:wf.remove(e)
        wf.find('.//Device_Level_Data_Caching_Mode').text='TURNED_OFF'
        wf.find('.//File_Path').text=f'traces/{trace}-small.trace'
        cfg.write(wd/'c.xml',encoding='us-ascii',xml_declaration=True)
        ET.ElementTree(wf).write(wd/'t.xml',encoding='us-ascii',xml_declaration=True)
        result=wd/'t_scenario_1.xml'
        if result.exists():result.unlink()
        cmd=[str(orig) if stock else './MQSim','-i','c.xml','-w','t.xml']
        a=subprocess.run(cmd,cwd=wd,stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=120)
        (out/(tag+'.log')).write_text('exit_code='+str(a.returncode)+'\n'+a.stdout+'\n'+a.stderr)
        if not stock:a.check_returncode()
        doc=ET.parse(result)
        def get_int(k):return int(doc.findtext('.//'+k))
        n=get_int('Request_Count')
        m=re.search(r'total requests generated: (\d+) total requests serviced:(\d+)',a.stdout)
        assert int(m[1])==int(m[2])==n==len((wd/f'traces/{trace}-small.trace').read_text().splitlines())
        digest=hashlib.sha256(result.read_bytes()).hexdigest()
        (out/(tag+'.xml.gz')).write_bytes(gzip.compress(result.read_bytes(),mtime=0))
        entry=[lanes,rate,trace,n,get_int('End_to_End_Request_Delay'),get_int('Max_End_to_End_Request_Delay'),digest,a.returncode]
        print(tag,entry,flush=True)
        return entry
    if args.confirm:
        i=solution('DEV-MQ-03')[1]
        baseline=json.loads((out/'mqsim.json').read_text())['records'][2*i-2:2*i]
        checked=[]
        for row in baseline:
            raw=replay(*row[:3],f'repeat-stock-{row[2]}',True)
            rerun=replay(*row[:3],f'repeat-mq-{row[2]}')
            assert raw[:-1]==rerun[:-1] and rerun==row
            checked.append(dict(stock=raw,adapted=rerun,original_full_xml_match=True))
        save('repeat-mqsim',dict(choice=i,records=checked))
        return
    stock=replay(4,333,'tpcc','mq-stock',True)
    entries=[]
    for i,(lanes,rate) in enumerate(itertools.product([1,4],[166,333,500]),1):
        for trace in ['tpcc','wsrch']:
            entries.append(replay(lanes,rate,trace,f'mq-{i}-{trace}'))
    assert stock[:-1]==entries[8][:-1]
    details=dict(commit=name,compiler=run(['g++','--version']).splitlines()[0],stock=stock,
                 block_no_per_plane=128,caching='TURNED_OFF',records=entries,
                 fields=['lanes','rate','trace','request_count','mean_us','max_us','xml_sha256','exit_code'])
    save('mqsim',details)
if args.mode=='mqsim':mqsim()
