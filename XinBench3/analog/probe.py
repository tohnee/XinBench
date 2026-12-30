from sim import *
# Development stress set. Final hold-out tuples differ.
PRIVATE=DEV
import time
ref={'6T':dict(down=8,up=3,**{'pass':5},wl=975),'8T':dict(gate=8,foot=9,keep=4,bias=225),
'BL':dict(n1=6,p1=11,n2=18,p2=27),'1T1C':dict(access=8,cell=19,read=250,write=500)}
t=time.time()
for n,a in ref.items():
    for c in (*PUBLIC,*PRIVATE):
        tr={}
        try:print(n,c[0],simulate(n,a,c,tr),flush=True)
        except Exception as e:print(n,e,flush=True);break
print(time.time()-t)
