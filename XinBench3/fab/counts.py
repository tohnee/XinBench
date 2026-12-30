"""Count admissible policies without looking at the measurements."""
from functools import lru_cache
from math import factorial,comb
from itertools import product

@lru_cache(None)
def spares(i=0,r=0,c=0,half=0,two=False):
    if i==10:return 1
    return sum(spares(i+1,r+u,c+v,0 if i==4 else half+v,v==2)
        for u in range(5)for v in range(3)if r+u<=18 and c+v<=9 and half+v<=6 and not(two and v==2))

@lru_cache(None)
def regions(i=0,c=0,bank=0,s=0,first=None,last=None):
    if i==16:return int(s+(first!=last)<=6)
    return sum(regions(i+1,c+w,0 if i%4==3 else bank+w,s+(i!=0 and k!=last),k if i==0 else first,k)
               for k,w in enumerate((0,1,3,6))if c+w<=34 and bank+w<=13 and s+(i!=0 and k!=last)<=6)
def sizes():
    phases=sum(sum((0,1,1,2)[i]for i in x)<=5 and not any(i==j!=0 for i,j in zip(x,x[1:]))
               for x in product(range(4),repeat=8))
    return {'BIRA':spares(),'PAIR':factorial(8)*phases,'CODE':regions(),'SPARE':4**8,
        'RAIL':factorial(4)**3*16,'TRIM':5**4*sum(comb(12,i)*2**i for i in range(8))}
if __name__=='__main__':print(sizes())
