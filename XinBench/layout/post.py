"""Local post-layout replay of three verified ICLayout flat submissions.

The original adapters and scoring logic run unchanged. Their DockerTool transport
is replaced at runtime with a bounded list of local, non-shell invocations.
"""
import dataclasses,json,os,sys,subprocess,tomllib,re,shutil,traceback
from pathlib import Path
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from convert import DB,PYTHON,CASES,CASE_HASH,RUNNER,locked,digest,check,parse
if __name__=='__main__' and not sys.flags.isolated:
    os.execv(str(PYTHON),[str(PYTHON),'-I','-B',str(Path(__file__).resolve()),*sys.argv[1:]])
TOOL=HERE/'.tool'
IC=RUNNER.parents[2]
ADAPTERS={
 'eda/backends/magic.py':'71236a01a225e28e194f74f4148b81e32fa0dfafeff9293c78fb4976e94b60e4',
 'eda/backends/ngspice.py':'7737127096c7ea9b33ebe490125ec8d88b4088c07753ef368f9e7bb1abe8a6c8',
 'eda/_scripts/magic_netlist.py':'46bfd1bb0d12df87766e94e6086ccd1d2043c9ec85322593fbfe0548dfbd33dc',
 'eda/_scripts/magic_ports.py':'6494d4cba0728fcdad83ba1ac2e01dd9f5457ca92b0ebe4489be4d2aae8306bf',
 'evaluation/scoring.py':'01bc8c3531427c9b56828dbc8c5e0591587041c7f469571fd2c38125b2e4a6c7',
 'evaluation/plans.py':'7e2df32fd9c5db0f1f671036b1ef20632c5d6f74c90d3a1b7cef40cf75b68406'}
for name,h in ADAPTERS.items():locked(IC/name,h)
sys.path[:0]=[str(IC.parent),str(TOOL/'lib')]
from benchmarking.eda.backends import magic,ngspice
from benchmarking.evaluation import parse_evaluation
from benchmarking.evaluation.scoring import score_layout
from benchmarking.execution.tools import ToolResult
from benchmarking.files import Asset

MODELS={'NMOS_VTG.inc':'62b301162a0889e52fd0ce590b9e5b6393a507c96b7a4825e4721143bd9a8197',
 'NMOS_VTL.inc':'1c80d86657f3b37c6c5465691b5de68883ad08797ccd2dc25c591ff1d0682426',
 'PMOS_VTG.inc':'c72fa9eff863aa40260e68c3226324e24ee9bbb4825c9ccfd63ee2c76aae44b1',
 'PMOS_VTL.inc':'9b5d6a5ffda16b8fb06f2a0b2824db8c8e1731275509e3bccedbe80994b1a430'}
TECH='f6d8f7936f449cec8d19068881cccf1f79773a07dad2abee4dcb68c33b3a538e'
def save(path,d):path.write_text(json.dumps(d,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
def read(path):return json.loads(path.read_text())
def bundle(wd,files,source):
    wd.mkdir(parents=True,exist_ok=True)
    ids={}
    for name,data in files.items():
        p=wd/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
        ids[name]=Asset(data,'text').identity()
    save(wd/'manifest.json',dict(files=ids,provenance=source))
    return str(wd)

def local_tool(wd,step):
    class Local:
        """Only command execution and the /workspace mount path differ."""
        def __init__(self,image,version_command,timeout_seconds):
            self.timeout=timeout_seconds
            self.env=dict(PATH=str(TOOL/'magic/bin')+':'+os.environ['PATH'],
                          HOME=str(wd),LANG='C',LC_ALL='C',PYTHONDONTWRITEBYTECODE='1',
                          TMPDIR=str(wd))
            check(version_command in (['ngspice','--version'],['magic','--version']),'unexpected tool')
            vers=subprocess.check_output(version_command,env=self.env,stderr=subprocess.STDOUT,timeout=30,cwd=wd,text=True)
            exe=Path(shutil.which(version_command[0],path=self.env['PATH'])).resolve()
            self.identity=dict(tool_version=vers.strip(),execution='local native',executable=str(exe),
                               sha256=digest(exe.read_bytes()))
            if version_command[0]=='magic':
                check(vers.strip()=='8.3.701','Magic release mismatch')
                library=TOOL/'magic/lib/magic/tcl/tclmagic.dylib'
                if library.is_file():self.identity.update(tclmagic_sha256=digest(library.read_bytes()))
            save(wd/(step+'-version.json'),self.identity)
        def run(self,command,files,requested,environment=None):
            allowed={('python','magic_ports.py'):'ports',('python','magic_netlist.py'):'rc',
                     ('ngspice','-b','-o','ngspice.log','deck.spice'):step}
            stage=allowed[tuple(command)]
            root=wd/stage;root.mkdir()
            for name,a in files.items():
                p=root/name
                check(p.resolve().is_relative_to(root),'output outside tool directory')
                p.parent.mkdir(parents=True,exist_ok=True)
                b=a.content
                if name in ('extract.tcl','deck.spice'):
                    b=b.replace(b'/workspace/support/',str(root/'support').encode()+b'/')
                p.write_bytes(b)
            if command[0]=='python':
                check(files[command[1]].sha256==ADAPTERS['eda/_scripts/'+command[1]],'wrong adapter')
                command=[sys.executable,'-I','-B',command[1]]
            env=self.env|{k:v.replace('/workspace',str(root)) for k,v in (environment or {}).items()}
            p=subprocess.run(command,cwd=root,env=env,stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=self.timeout)
            (root/'console.log').write_bytes(p.stdout)
            assets={n:Asset((root/n).read_bytes(),f) for n,f in requested.items() if (root/n).is_file()}
            missing=sorted(set(requested)-set(assets))
            save(root/'invocation.json',dict(command=command,returncode=p.returncode,missing=missing,
                 outputs={k:a.identity() for k,a in assets.items()}))
            return ToolResult(p.returncode,'Missing outputs: '+repr(missing) if missing else '',assets,
                              {'console':Asset(p.stdout,'text')})
    return Local

def row(r):
    return dict(status=str(r.status),reason=r.reason,
                measurements={k:dataclasses.asdict(v) for k,v in r.measurements.items()},
                outputs={k:v.identity() for k,v in r.outputs.items()})
def run(top,wd,baseline_only):
    case=tomllib.loads(locked(CASES/top/'case.toml',CASE_HASH[top]).decode())
    pdk=tomllib.loads(locked(HERE/'pdk.toml','742a50ec359f9e94a045dd7d38fa0c1312f38b8a415fb1b59b91eb28f1468700').decode())
    task=case['task'];ev=task['evaluation']
    plan=parse_evaluation(json.dumps(ev).encode(),file_format='json')
    jobs={j.id:j for j in plan.jobs}
    inputs=task['inputs']|task['evaluator_inputs']
    def asset(name):
        spec=inputs[name];return Asset(locked(CASES/top/spec['path'],spec['sha256']),spec['format'])
    backends=case['toolchain']['backends']
    q=dict(id=case['id'],case_sha256=CASE_HASH[top],adapters=ADAPTERS,mode='local native replay',
           models_sha256=MODELS,original_tech_sha256=TECH,
           frozen_baseline=plan.pre_layout['source_nominal']['measurements'],jobs={},score=None)
    def step():save(wd/'summary.json',q)
    models=bundle(wd/'models',{'tran_models/models_nom/'+k:locked(TOOL/'models_nom'/k,h) for k,h in MODELS.items()},
                  pdk['profiles']['openram-models']['source'])
    def sim(name,dut):
        with patch.object(ngspice,'DockerTool',local_tool(wd,name)):
            sim=ngspice.NgspiceDocker(**(backends['ngspice']['settings']|dict(support=models)))
            return sim.run(jobs['nominal'],dict(startup=asset('ngspice_startup'),deck=asset('performance'),dut=dut))
    check(ev['pre_layout']['jobs']['source_nominal']['parameters']==jobs['nominal'].parameters,'baseline deck parameters')
    q['source_nominal']=row(sim('source_nominal',asset('netlist')))
    q['source_exact_match']=q['source_nominal']['measurements']==q['frozen_baseline']
    step()
    check(q['source_nominal']['status']=='passed' and q['source_exact_match'],'source baseline differs from case')
    if baseline_only:return q
    r=HERE.parent/'results/00-layout'/case['id']
    receipt=read(r/'receipt.json');check(receipt['status']=='complete','incomplete receipt')
    raw=receipt['answer'].encode()
    physical=r/'physical'
    d=read(physical/'validation.json')
    check(d['id']==case['id'] and d['converted'] and receipt['answer_sha256']==digest(raw)==d['answer_sha256'],'answer binding')
    check(all(n[-1].casefold() in jobs['parasitics'].parameters['ports'] for n in parse(raw)['labels']),'unexpected label')
    gds=locked(physical/'layout.gds',d['gds_sha256'])
    q.update(answer_sha256=digest(raw),gds_sha256=digest(gds),validation_sha256=digest((physical/'validation.json').read_bytes()))
    for name in ('artifact','drc','lvs','geometry'):
        a=d[name];q['jobs'][name]=dict(status=a['status'],reason=a['reason'],measurements=a['details'].get('measurements',{}))
        if name in ('drc','lvs') and a['status'] in ('passed','failed'):
            locked(physical/name/'report.db',a['details']['report_sha256'])
    if not all(a['status']=='passed' for a in q['jobs'].values()):
        q['score']=score_layout(plan,q['jobs']);step();return q
    settings=backends['rc']['settings']
    profile=pdk['profiles'][settings['support']]['files']['freepdk45.tech']
    tech=locked(TOOL/'freepdk45.tech',TECH).decode()
    for change in profile['replace']:
        check(tech.count(change['old'])==1,'tech patch mismatch')
        tech=tech.replace(change['old'],change['new'])
    support=bundle(wd/'tech',{'freepdk45.tech':tech.encode()},pdk['source'])
    with patch.object(magic,'DockerTool',local_tool(wd,'magic')):
        rc=magic.MagicRCDocker(**(settings|dict(support=support)))
        result=rc.run(jobs['parasitics'],dict(layout=Asset(gds,'gds'),task=Asset(json.dumps(task).encode(),'json')))
    q['jobs']['parasitics']=row(result);step()
    if (wd/'rc/console.log').is_file():
        messages=(wd/'rc/console.log').read_text(errors='replace').splitlines()
        q['magic_warnings']=[x for x in messages if 'warning' in x.lower()]
        q['magic_nets']=[x for x in messages if re.match('Total Nets:|Nets extracted:|Nets output:',x)]
    if result.status=='passed':
        dut=result.outputs['netlist']
        q['rc_cards']={c:len(re.findall(r'(?mi)^'+c+r'\S*\s',dut.content.decode())) for c in ['M','R','C']}
        for line in dut.content.decode().splitlines():
            s=line.strip().lower()
            check(not s or s.startswith(('*','+','m','r','c','.subckt ','.ends')),'unrecognized extracted SPICE card')
        q['jobs']['nominal']=row(sim('nominal',dut));step()
    q['score']=score_layout(plan,q['jobs'])
    step();return q

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('--baseline-only',action='store_true')
    p.add_argument('--name',choices=list(CASE_HASH))
    p.add_argument('--out',default='post')
    args=p.parse_args()
    root=(HERE/args.out).resolve();check(root.is_relative_to(HERE),'outside layout')
    errors=0
    for t in ([args.name] if args.name else list(CASE_HASH)):
        wd=root/t;wd.mkdir(parents=True,exist_ok=False)
        try:
            r=run(t,wd,args.baseline_only)
            if not args.baseline_only and (r['score'] or {}).get('value') is None:errors+=1
            print(t,'baseline',r['source_nominal']['status'],r['source_exact_match'],'jobs',{k:v['status'] for k,v in r['jobs'].items()},'score',(r['score'] or {}).get('value'),flush=True)
        except Exception:
            errors+=1
            trace=traceback.format_exc()
            print(trace,flush=True);(wd/'error.log').write_text(trace)
    sys.exit(bool(errors))
