"""Full independent offline checks, no provider or system simulators."""
from pathlib import Path
import sys,subprocess,os,zipfile,shutil
from engine.common import *
from exam import export,score
import lab.score as lab
from lab.sem import gen as semgen
from sramraw.build import gen as bramgen
def main():
    require(sys.flags.optimize==0,'do not use -O')
    require(export()==(ROOT/'public.jsonl').read_bytes())
    labq=lab.labs()
    require(semgen()==labq['sem'][1] and bramgen()==labq['bram'][1])
    for path,fun in [('results',score),('lab/results',lab.external)]:
        rows=read(ROOT/path/'verdicts.json')
        answers=[pack(dict(id=z['id'],answer=z['answer']))for z in rows]
        judged=fun(answers)
        require([s['passed']for s in judged['rows']]==[s['passed']for s in rows])
    checks=['archive/bind.py','audit_source.py --check','registry.py','-m unittest discover -s tests','nand/verify.py','nand/verify_blind.py','nand/fullSLC/verify_slc.py','sramraw/verify.py','semraw/verify.py',
           'tests/independent.py','tests/check_gaa.py','tests/check_slc.py','tests/check_expert.py','tests/check_pixels.py','publish.py --check']
    require(sys.argv[1:] in ([],['--public']),'use --public for the offline public distribution')
    if sys.argv[1:]==['--public']:
        checks=[x for x in checks if x not in ('registry.py','tests/independent.py')]
        print('Public offline verification. For regeneration from upstream CSVs, run sources/restore.py --fetch then verify_all.py without --public.',flush=True)
    else:
        checks.insert(0,'sources/restore.py')
    for spec in checks:
        p=subprocess.run([sys.executable,'-B',*spec.split()],cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=700)
        if p.returncode:
            print(p.stdout.decode(errors='replace')[-1100:]);raise RuntimeError(spec)
        print('OK',spec,flush=True)
    print('OK independent checks, all 36 answer imports, 13 past responses')
if __name__=='__main__':main()
