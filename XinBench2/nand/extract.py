"""Read only numeric graphics arrays from nine fixed ScienceDB files, never macros."""
from pathlib import Path
import hashlib,json
import numpy as np
from fig import decode
ROOT=Path(__file__).resolve().parent
def read_source():
    d={};manifest=json.loads((ROOT/'manifest.json').read_text())
    for n,rec in manifest.items():
        p=ROOT/'raw'/n
        b=p.read_bytes()
        assert len(b)==rec['bytes'] and hashlib.md5(b).hexdigest()==rec['md5'] and hashlib.sha256(b).hexdigest()==rec['sha256']
        a=decode(p)[0]['__function_workspace__'][0,0].MCOS['arr'].ravel()[0]
        k=p.stem
        if k.startswith('Layer_Error'):
            assert np.array_equal(a[97],np.arange(1,129)) and a[250]=='Layer#' and a[309]=='Error Bit Count'
            assert a[161]==k[-3:]+' Mode Layer Error Bit Count'
            assert np.all(a[98]==np.floor(a[98]))
            d[k]=a[98].astype(int).tolist()
        elif k.startswith('Data_Pattern'):
            m,j=(291,134) if k.endswith('Cl') else (300,143)
            assert a[m-4]=='TLC Mode' and a[j-4]=='SLC Mode'
            assert np.array_equal(a[m-1],np.arange(1,10)) and np.array_equal(a[j-1],np.arange(10,14))
            labels=['111','011','001','000','010','110','100','101','random','0','1','5A','random']
            assert any(isinstance(x,np.ndarray) and x.shape==(13,) and x.tolist()==labels for x in a)
            d[k]=[list(v) for v in zip(labels,a[m].tolist()+a[j].tolist())]
        elif k.startswith('YMTC_Fluent'):
            i,nm,u,t=(289,1134,481,422) if k.endswith('Cl') else (288,836,490,426)
            assert np.array_equal(a[i-1],np.arange(1,nm+1)) and a[u]=='△I(A)' and a[t]=='Run Time(s)'
            assert np.max(abs(a[i]*1000-np.rint(a[i]*1000)))<1e-7
            d[k]=np.rint(a[i]*1000).astype(int).tolist()
        elif k.startswith('Bit_Error_Map'):
            first,step={'Bit_Error_Map_TLC_Before':(62,16),'Bit_Error_Map_Cl_TLC':(87,24),'Bit_Error_Map_Cl_TLC_1':(97,24)}[k]
            d[k]=[]
            for ix in range(128):
                j=first+ix*step;x,y=a[j:j+2]
                assert np.array_equal(x,np.arange(20000,47457)) and x.shape==y.shape
                layer=128-ix
                assert np.all((y==layer)|np.isnan(y))
                d[k].extend([layer,int(c)] for c in x[np.isfinite(y)])
            assert len(d[k])==len(set(map(tuple,d[k])))
        else:raise ValueError(k)
    return d
if __name__=='__main__':
    d=read_source();print({k:len(v) for k,v in d.items()})
    (ROOT/'observed.json').write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n')
