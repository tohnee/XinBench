import numpy as np
from scipy.io import loadmat
from scipy.io.matlab._mio5 import varmats_from_mat
from io import BytesIO
def decode(p):
 f=loadmat(p,simplify_cells=True)
 raw=f['__function_workspace__'].tobytes()
 stream=BytesIO(b' '*116+b'\x00'*8+raw[:4]+raw[8:])
 return [loadmat(s,simplify_cells=True) for name,s in varmats_from_mat(stream)]
if __name__=='__main__':
 import sys
 X=decode(sys.argv[1])
 for d in X:
  for k,v in d.items():
   if k not in ('__version__','__header__','__globals__'):print(repr(k),type(v),str(v)[:570])
