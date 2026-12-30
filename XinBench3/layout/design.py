"""Enumerate discrete policies using KLayout-derived area matrices. Development and reference checks only."""
import numpy as np,json,itertools,math
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def allstats(n):
 p,h=[json.loads((ROOT/(n+'.'+s+'.json')).read_bytes())for s in ('public','hidden')]
 m=len(p['slots']);sel=np.asarray(list(itertools.combinations(range(m),p['count'])),dtype=np.int16)
 x=np.zeros((len(sel),m),dtype=np.int32)
 x[np.arange(len(sel))[:,None],sel]=1
 proj=x@np.int32(p['projection'])
 z=[]
 for d in (p,h):
  mt=np.int32(d['rows'])
  b=mt[None,:,4]+x@mt[:,5:].T
  target=72000 if n=='WD'else 179000
  loss=np.maximum(0,target-b).sum(axis=1)
  width=len({r[0]for r in d['rows']})
  a=b.reshape(len(sel),-1,width)
  grad=np.abs(np.diff(a,axis=1)).sum(axis=(1,2))+np.abs(np.diff(a,axis=2)).sum(axis=(1,2))
  mx=np.maximum(np.abs(np.diff(a,axis=1)).max(axis=(1,2)),np.abs(np.diff(a,axis=2)).max(axis=(1,2)))
  z.append(np.stack([b.min(axis=1),b.max(axis=1),loss,grad,mx,proj],axis=1))
 return sel+1,*z
if __name__=='__main__':
 for n in ('WD','SA'):
  s,p,h=allstats(n)
  for z in [p,h]:print(n,len(s),np.percentile(z,[0,5,25,50,75,95,100],axis=0).astype(int))
  a,b,c=(45500,130000,24000) if n=='WD'else (135000,241000,17500)
  mask=lambda v:(v[:,0]>=a)&(v[:,1]<=b)&(v[:,5]<=c)
  for filt in (mask(p),mask(h),mask(p)&mask(h)):
   print(filt.sum())
   for z in [p,h]:
    if filt.any():print(np.percentile(z[filt],[0,20,50,100],axis=0).astype(int))
