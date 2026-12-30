"""Non-reference public examples, separate calibration stress, no final condition."""
from circuits import *
from itertools import product
TRAIN={
 'EQ':[(10,7,70,30),(12,7,70,30),(10,10,70,30),(10,7,80,30),(10,7,70,40),
       (12,9,65,35),(11,8,80,40),(10,9,60,35)],
 'SA':[(28,36,120,0,0,0),(28,36,120,-20,-20,15),(28,36,120,-10,-10,15),
       (28,36,120,-10,-10,25),(28,36,105,-10,-10,15),(28,36,135,-10,-10,15),
       (34,36,120,-10,-10,15),(28,42,120,-10,-10,15),(30,38,110,-15,-15,10)]}
def train():
    out={}
    for n,choices in TRAIN.items():
        out[n]=[]
        for choice in choices:
            answer=dict(zip(RANGES[n],choice))
            m=batch(n,answer,VISIBLE+DEV)
            out[n].append(dict(z=answer,measurement=m))
    return out
def extremes():
    # Exercise independent boundary settings; enforce the contractual codebook.
    report={}
    for n,grid in RANGES.items():
        runs=[]
        for trial in product(*(v[:2] for v in grid.values())):
            z=dict(zip(grid,trial))
            if validate(n,z):continue
            r=batch(n,z,VISIBLE+DEV);runs.append([trial,r])
        report[n]=len(runs);print(n,len(runs),'extreme vectors,',6*len(runs),'valid simulations',flush=True)
    return report
if __name__=='__main__':
    import sys
    if '--extreme'in sys.argv:extremes()
    else:
        p=HERE/'training.json';r=train()
        if '--write'in sys.argv:p.write_text(json.dumps(r,indent=2)+'\n')
        if r!=json.loads(p.read_bytes()):raise RuntimeError('calibration drift')
        print('17 public anchors and margin checks, 102 simulations')
