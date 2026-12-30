"""Re-evaluate whole physical submissions without any new model calls."""
from recount import *
import subprocess,tempfile
for s,l,c in all_cases():
    if s!='00-layout':continue
    i=c['id']
    if len(sys.argv)>1 and i not in sys.argv[1:]:continue
    p=ROOT/'results'/s/i
    if not (p/'receipt.json').exists():continue
    t=read(p/'ticket.json');r=read(p/'receipt.json');ticket_read(c,l,t);receipt_read(t,r)
    if r['status']!='complete':continue
    with tempfile.TemporaryDirectory() as w:
        f=Path(w)/'input.txt';f.write_bytes(r['answer'].encode())
        subprocess.run([sys.executable,'-B',str(ROOT/'layout/convert.py'),i,str(f),str(p/'physical')],check=True,timeout=1200)
