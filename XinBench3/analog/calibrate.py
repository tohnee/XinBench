"""Public-only sensitivity measurements. No final labels enter cases()."""
from sim import *
from concurrent.futures import ThreadPoolExecutor
steps={'6T':((7,3,4,975),(1,1,1,25)),'8T':((8,8,4,225),(1,1,1,25)),'BL':((6,9,16,26),(1,1,2,2)),'1T1C':((7,18,225,475),(1,1,25,25))}
fields={'6T':('down','up','pass','wl'),'8T':('gate','foot','keep','bias'),'BL':('n1','p1','n2','p2'),'1T1C':('access','cell','read','write')}
pol={'6T':[-1,1,-1,-1,1],'8T':[1,-1,1,1,1],'BL':[-1,-1,-1,1,1],'1T1C':[-1,-1,-1,1]}
def calc():
 out={}
 with ThreadPoolExecutor(max_workers=3)as pool:
  for n,(base,delta) in steps.items():
   rows=[]
   for j in (-1,0,1,2,3):
    a={k:x+d*(i==j)for i,(k,x,d)in enumerate(zip(fields[n],base,delta))}
    v=list(pool.map(lambda c:simulate(n,a,c),PUBLIC))
    m={k:(min if p<0 else max)(y[k] for y in v)for p,k in zip(pol[n],v[0])}
    rows.append(dict(answer=a,worst=m))
   out[n]=rows
 return out
if __name__=='__main__':
 import sys
 p=HERE/'public_calibration.json';facts=calc()
 if '--write' in sys.argv:p.write_text(json.dumps(facts,indent=2)+'\n')
 if json.loads(p.read_bytes())!=facts:raise RuntimeError('Public calibration changed')
 print('Public sensitivity anchors verified, 20 candidates and 60 corner simulations.')
