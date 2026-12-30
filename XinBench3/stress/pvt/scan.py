from circuits import *
import itertools
def candidates():
 eq=[(p,q,b,d)for p,q in ((10,10),(11,9),(12,7),(13,6),(14,4))for b,d in ((60,40),(65,35),(65,40),(70,30),(70,35),(70,40),(75,30),(75,35),(80,30))]
 sa=[(n,p,t,-15,-15,c)for n,p in ((28,42),(30,38),(32,36),(34,36),(36,34))for t in (105,120,135)for c in (15,20,25)]
 sa+=[(32,36,120,q,q,c)for q,c in ((-20,20),(-10,20),(-5,20),(0,0),(-15,10),(-15,30))]
 return dict(EQ=eq,SA=sa)
def run():
 for n,params in candidates().items():
  for v in params:
   s=dict(zip(RANGES[n],v))
   r=batch(n,s,VISIBLE+DEV)
   print(json.dumps([n,s,r]),flush=True)
if __name__=='__main__':run()
