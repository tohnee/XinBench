"""Read-only recheck of the three native post-layout records. No model calls."""
import json,os,re,runpy,shutil,statistics,sys,tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from convert import PYTHON,make_gds,geometry,parse
if __name__=='__main__' and not sys.flags.isolated:
    os.execv(str(PYTHON),[str(PYTHON),'-I','-B',str(Path(__file__).resolve()),*sys.argv[1:]])
from post import (read,CASES,CASE_HASH,MODELS,tomllib,digest,check,locked,RUNNER,
                  parse_evaluation,score_layout)
from klayout import db

def audit(top,root):
    case=tomllib.loads(locked(CASES/top/'case.toml',CASE_HASH[top]).decode())
    task=case['task']
    plan=parse_evaluation(json.dumps(task['evaluation']).encode(),file_format='json')
    art=HERE.parent/'results/00-layout'/case['id'];physical=art/'physical'
    m=read(art/'receipt.json');v=read(physical/'validation.json')
    wd=root/top;q=read(wd/'summary.json')
    check(m['status']=='complete' and case['id']==v['id']==q['id']==m['id'],'id')
    check(q['case_sha256']==CASE_HASH[top],'case')
    locked(physical/'validation.json',q['validation_sha256'])
    raw=m['answer'].encode()
    check(digest(raw)==v['answer_sha256']==q['answer_sha256']==m['answer_sha256'],'answer')
    gds=locked(physical/'layout.gds',q['gds_sha256'])
    check(v['gds_sha256']==digest(gds),'GDS')
    jobs=q['jobs']
    check(set(jobs)=={j.id for j in plan.jobs},'job roster')
    reader=runpy.run_path(str(RUNNER))
    pdk=tomllib.loads(locked(HERE/'pdk.toml','742a50ec359f9e94a045dd7d38fa0c1312f38b8a415fb1b59b91eb28f1468700').decode())
    cfg=dict(top_cell=top,subcircuit=top,max_bytes=task['output']['max_bytes'],
             constraints=task['constraints'],required_categories=pdk['backends']['openram-drc']['settings']['required_categories'])
    old=Path.cwd()
    with tempfile.TemporaryDirectory(dir=HERE) as temp:
        tmp=Path(temp)
        try:
            os.chdir(tmp);make_gds(db,top,parse(raw),tmp/'candidate.gds')
            check((tmp/'candidate.gds').read_bytes()==gds,'roundtrip')
            check(reader['artifact'](cfg)=='' and jobs['artifact']['status']=='passed','artifact')
            for name in ('drc','lvs'):
                r=physical/name
                locked(r/'report.db',v[name]['details']['report_sha256'])
                check((r/'complete.txt').read_text()=='complete\n','incomplete run')
                os.chdir(r);status,msg,details=reader[name](cfg)
                check(status==jobs[name]['status']==v[name]['status']=='passed',name)
                check(all(v[name]['details'][k]==value for k,value in details.items()),name+' details')
            os.chdir(tmp);(tmp/'lvs').mkdir()
            shutil.copy(physical/'lvs/report.db',tmp/'lvs/report.db')
            result=geometry(cfg,tmp,True)
            check(result==v['geometry'] and result['details']['measurements']==jobs['geometry']['measurements'],'geometry')
        finally:os.chdir(old)
    for stage in ('ports','rc','source_nominal','nominal'):
        step=wd/stage
        run=read(step/'invocation.json')
        check(run['returncode']==0 and not run['missing'],stage)
        for name,props in run['outputs'].items():locked(step/name,props['sha256'])
    for stage in ('ports','rc'):check((wd/stage/'candidate.gds').read_bytes()==gds,'RC input')
    check((wd/'ports/extraction.gds').read_bytes()==(wd/'rc/extraction.gds').read_bytes(),'flat layout')
    check(read(wd/'rc/interface-check.json')['status']==jobs['parasitics']['status']=='passed','extraction')
    extracted=locked(wd/'rc/extracted.spice',jobs['parasitics']['outputs']['netlist']['sha256'])
    check(extracted==(wd/'nominal/dut.spice').read_bytes(),'DUT handoff')
    check((wd/'source_nominal/dut.spice').read_bytes()==(CASES/top/'materials/circuit.spice').read_bytes(),'baseline DUT')
    for stage,row in [('source_nominal',q['source_nominal']),('nominal',jobs['nominal'])]:
        step=wd/stage
        for k,h in MODELS.items():locked(step/'support/tran_models/models_nom'/k,h)
        expected=(CASES/top/'materials/testbench.spice').read_bytes()
        actual=(step/'deck.spice').read_bytes()
        # The stored path is the original local workspace path at replay time.
        actual=re.sub(rb'(?m)^(\.include )/[^\n ]+/support/tran_models/',rb'\1/workspace/support/tran_models/',actual)
        check(expected==actual,stage+' deck')
        check((step/'.spiceinit').read_bytes()==(CASES/top/'materials/ngspice.spiceinit').read_bytes(),stage+' startup')
        check(row['status']=='passed',stage)
        locked(step/'waveform.raw',row['outputs']['waveform']['sha256'])
        text=(step/'ngspice.log').read_text()
        for k,x in row['measurements'].items():
            values=re.findall(r'(?mi)^\s*'+re.escape(k)+r'\s*=\s*(\S+)',text)
            check(len(values)==1 and float(values[0])==x['value'],stage+' '+k)
    check(q['source_exact_match'] and q['source_nominal']['measurements']==plan.pre_layout['source_nominal']['measurements']==q['frozen_baseline'],'source control')
    score=score_layout(plan,jobs)
    check(score==q['score'] and score['components']['G']==1,'score')
    print(top,score['value'],q['rc_cards'])
    return score['value']
if __name__=='__main__':
    root=HERE/(sys.argv[1] if len(sys.argv)>1 else 'post')
    print('equal-weight mean',statistics.mean(audit(t,root) for t in CASE_HASH))
