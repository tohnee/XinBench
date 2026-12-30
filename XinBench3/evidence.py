"""Materialize the actual submitted designs from receipts, with consistency checks. Offline only."""
from bench import *
from analysis import OUT,directory
import subprocess,tempfile,collections,shutil
D=OUT/'designs'
def emit(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    b=data if type(data)==bytes else data.encode()
    if path.exists():check(path.read_bytes()==b,rel(path))
    else:path.write_bytes(b)
def analog(i,a,g,d):
    m=suite('ANA').sim
    for c in m.PUBLIC+m.PRIVATE:
        trace={}
        result=m.simulate(i.split('-')[-1],a,c,trace)
        check(g['corners'][c[0]]==result)
        emit(d/(c[0]+'.cir'),trace['net'])
        lines=[x.strip() for x in trace['log'].splitlines() if re.match(r'^obs[0-9]+\s*=',x)]
        check(lines);emit(d/(c[0]+'.meas'),'\n'.join(lines)+'\n')
def layout(i,a,g,d):
    m=suite('DFM')
    with tempfile.TemporaryDirectory()as work:
        p=Path(work)/'candidate.gds'
        c='from pathlib import Path;import sys,json;sys.path.insert(0,sys.argv[1]);import geo;geo.run(sys.argv[2],json.load(sys.stdin),True,Path(sys.argv[3]))'
        subprocess.run([m.interpreter(),'-I','-B','-c',c,str(m.ROOT),i.split('-')[-1],str(p)],input=pack(a['slots']),check=True,timeout=30)
        check(g['gds_sha256']==digest(p));emit(d/p.name,p.read_bytes())
def rtl(i,a,g,d):
    m=suite('RTL');k=m.K[i];design,ops=m.render(k,a)
    check(sha(design.encode())==g['rtl_sha256']and g['operations']==ops)
    ni,no,_,_=m.LIMITS[k];rows,_,_=m.vectors(k,True)
    test=''.join(f'{(rst<<(ni+no))|(addr<<no)|y:x}\n' for rst,addr,y,_,_ in rows)
    check(sha(test.encode())==g['vector_sha256'])
    emit(d/'dut.sv',design);emit(d/'tb.sv',m.testbench(ni,no,len(rows)));emit(d/'tests.hex',test)
    with tempfile.TemporaryDirectory()as work:
        w=Path(work)
        for p in ['dut.sv','tb.sv','tests.hex']:shutil.copyfile(d/p,w/p)
        m.call(w,'iverilog','-g2012','-s','tb','-o','sim','dut.sv','tb.sv')
        log=m.call(w,'vvp','sim')
        line=next(x for x in log.splitlines()if x.startswith('CHECK '))
        check(int(line.split()[1])==g['wrong']);emit(d/'run.txt',line+'\n')
        if g['synthesis_run']:
            m.call(w,'yosys','-q','-p','read_verilog -sv dut.sv; synth -top dut -noabc; check -assert; write_json cells.json')
            net=read(w/'cells.json')['modules']['dut']
            hist=collections.Counter(v['type'] for v in net['cells'].values())
            check(sum(hist.values())==g['generic_cells']);emit(d/'generic.json',pack(hist)+b'\n')
def generate(i,mode,v):
    r=directory(i,mode)/'receipt.json'
    if v['status']=='over_budget' and 'answer'in read(r):return 'over_budget_offline_in_supplement'
    if v['status']!='complete':return 'unavailable'
    check(v['receipt_sha256']==digest(r));a=read(r)['answer'];g=v['final']['metrics']
    if not g or g.get('invalid') or g.get('feasible') is False:return 'invalid'
    d=D/i/mode
    t=case_track(i)
    if t in ('ANA','DFM','RTL'):
        {'ANA':analog,'DFM':layout,'RTL':rtl}[t](i,raw_answer(a),g,d)
    else:
        check(evaluate(i,a,True)==v['final'])
    emit(d/'candidate.json',pack(raw_answer(a))+b'\n')
    emit(d/'metrics.json',pack(g)+b'\n')
    return 'reproduced'
if __name__=='__main__':
    q=verify()
    v=read(OUT/'verdicts.json')
    summary={i:{m:generate(i,m,v[i][m])for m in MODES}for i in q}
    emit(D/'index.json',pack(summary)+b'\n')
    print(collections.Counter(x for row in summary.values()for x in row.values()))
