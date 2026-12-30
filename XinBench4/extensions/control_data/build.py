"""Run using dram-bench/.venv/bin/python. No model/API calls.
Compare v24 independent recurrence, native Ramulator2 and Icarus FIFO.
Use only fresh, locally generated workloads and per-installation withheld seed.
"""
import hashlib, json, os, pathlib, random, secrets, sys, tarfile, itertools, subprocess, tempfile, math, csv
from pathlib import Path
DATA=Path(__file__).resolve().parent
ROOT=DATA.parents[2]
DB=Path(os.environ.get("DRAM_BENCH", ROOT/"dram-bench")).resolve()
PRIVATE=Path(os.environ.get("XIN4_CONTROL_PRIVATE", ROOT/"private-xinbench/v4/control")).resolve()
os.environ.update(PYTHONDONTWRITEBYTECODE="1",PATH=str(DB/"vault/v20/isolated-tools/iverilog-v13/bin")+os.pathsep+os.environ['PATH'])
sys.dont_write_bytecode=True
sys.path.insert(0,str(DB/'tools'))
os.chdir(DB)
from v24 import timing as eng, timing_native as device, timing_rtl as fifo
from v7.external import dream_run

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def save(path, obj):
    if path.exists() and json.loads(path.read_text())==obj: return
    if path.exists() and '--replace' not in sys.argv:raise ValueError(f"{path.name} has changed, use different output directory or --replace")
    path.write_text(json.dumps(obj,sort_keys=True,ensure_ascii=False,indent=1)+'\n')
def digest(obj):return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def workload(pattern, blocked=()):
    return dict(track="controller",requests=[[i*2,("REFab" if s=="F" else ("RD" if s[0]=="R" else "WR")),("*" if s=="F" else s[1]),0 if s=="F" else int(s[2])] for i,s in enumerate(pattern.split())],blocked=list(blocked))
def sample(rng):
    pattern=[]
    for i in range(rng.randint(7,13)):
        pattern.append('F' if i==4 else rng.choice('RW')+rng.choice('ABGH')+str(rng.randrange(3)))
    lo=rng.randint(52,220); hi=rng.randint(560,780)
    return workload(' '.join(pattern),[[0,rng.randrange(7)],[lo,lo+rng.randrange(17,60)],[hi,hi+rng.randrange(6,45)]])
def calibrate(factory, p, secret):
    rng=random.Random(secret+p['family'])
    family=p['family']
    base=['RA0 RA1','WA0 RA0 WA0','F WA0','RA0 WH0 RB1 RH1','WA0 RG1 WB1 RA0','RA1 RA1 RG0 F WH1']
    prompts=['RA0 WB1 RA1 RG0 WH1 F RB0 RB0', 'WH0 RG1 WB1 F WA0 RH0 RA0 WA1']
    streams=[workload(x) for x in base]+[workload(x,stall) for x,stall in zip(prompts,([[0,5],[80,137],[271,325],[1031,1112]],[[20,69],[155,191],[421,523],[2010,2080]]))]+[sample(rng) for _ in range(12)]
    tasks={f'Q{i}':dict(c,profile='p') for i,c in enumerate(streams)}
    data=dict(profiles={'p':p},tasks=tasks)
    rtl=fifo.run(data)
    rows=[]
    for k,c in tasks.items():
        trace=eng.schedule(p,c)
        native=device.controller(factory(p),p,c)
        if not trace==rtl[k]['rtl']==native:raise AssertionError((family,k,trace,native,rtl[k]['rtl']))
        rows.append([s[0] for s in trace])
    fields=['nRCD'] if family=='DDR5' else ['nRCDRD','nRCDWR']
    fields+=['nRP','nWTRL','nRTW','nRFC']
    public_p=dict(p,ck={f:n for f,n in p['ck'].items() if f not in fields})
    pub=dict(profile=public_p,fields=fields,calibration=[[s,y] for s,y in zip(base,rows)],target=[[s,c['blocked']] for s,c in zip(prompts,streams[len(base):])])
    priv=dict(profile=p,streams=streams,traces=rows,public_count=len(base))
    probes={}
    for f in fields:
        q=dict(p,ck=dict(p['ck'],**{f:p['ck'][f]+1}))
        probes[f]=[i for i,(c,tr) in enumerate(zip(streams,rows)) if [a[0] for a in eng.schedule(q,c)]!=tr]
        assert min(probes[f])<len(base),(family,f,probes[f])
    return pub,priv,dict(cases=len(streams),private_cases=12,commands=sum(map(len,rows)),mutations=sum(len([m for m in v['faults'] if m is not None]) for v in rtl.values()),sensitive=sorted(probes),all_equal=True,hidden_commit=digest(priv))
def main():
    PRIVATE.mkdir(parents=True,exist_ok=True,mode=0o700)
    key=PRIVATE/'seed'
    if not key.exists():
        with key.open('x') as f:f.write(secrets.token_hex(32))
        key.chmod(0o600)
    secret=key.read_text().strip()
    factory=device.native_factory()
    pub={}; priv={}; evidence={}
    for i,p in enumerate(eng.profiles()):
        if i not in (3,6,8):continue
        k='CTL-'+p['family']
        pub[k],priv[k],evidence[k]=calibrate(factory,p,secret)
        print(k,evidence[k])
    d=dream_run()
    assert d['attempted']==162 and d['returned']==59 and d['rows']==json.loads(Path('results/v7/dream.json').read_text())['rows']
    # Exact fixed point mW, ps, MB/s with 10^-3 resolution; round once.
    cols=['capacity_gbytes','dies','bw_gbytes','worst_power_w','worst_latency_ns']
    rows=[[int(r[k]) if j<2 else round(1000*r[k]) for j,k in enumerate(cols)] for r in d['rows'].values()]
    pub['CTL-DREAM']=rows
    evidence['CTL-DREAM']=dict(sweep=d['plan_sha256'],tried=d['attempted'],returned=len(rows),table_sha256=digest(rows))
    locks=['tools/v24/timing.py','tools/v24/timing_rtl.py','tools/v24/timing_native.py','data/v24/timing-fifo.sv','tools/v15/observe.sv','tools/v7/external.py','vendor/ramulator2.tar.gz','vault/v12/timing/OpenHBM.tgz','vault/v6/pr481base.tgz','vault/v6/pr481final.tgz','vault/v7/DreamRAM.tgz']
    save(PRIVATE/'timing.json',priv)
    save(DATA/'inputs.json',pub)
    save(DATA/'evidence.json',dict(results=evidence,sha256={p:sha(Path(p)) for p in locks},commit_seed=sha(key)))
if __name__=='__main__':main()
