from circuits import *
import time
def task(n,v,verbose=True):
 a=dict(zip(RANGES[n],v));out=batch(n,a,VISIBLE+DEV)
 if verbose:print(n,v,*(f'{k}={list(m.values())}'for k,m in out.items()),sep='\n',flush=True)
 return out
if __name__=='__main__':
 t=time.monotonic()
 for v in [(12,7,75,35),(15,4,65,30),(10,10,85,40),(8,6,100,50)]:task('EQ',v)
 for v in [(24,32,120,-15,-15,20),(32,44,130,-15,-15,20),(35,40,170,-20,-20,20),(20,30,95,-10,-10,15)]:task('SA',v)
 print(time.monotonic()-t)
