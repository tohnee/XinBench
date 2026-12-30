"""Extract the two SLC maps as complete sparse JSON, preserving NaNs by convention."""
from pathlib import Path
import sys,json,hashlib
from collections import Counter
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
from fig import decode

SOURCES={'Bit_Error_Map_Cl_SLC.fig':('4f6a7d6c954852539e44ca4447cf9556',87,40001),
         'Bit_Error_Map_Cl_SLC_1.fig':('71b9e1a027030af1edc248120b3d9a9b',97,37457)}
def require(test,msg):
    if not test:raise ValueError(msg)
def save(name,data):
    (D/name).write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
def run():
    prior=json.loads((D.parent/'manifest.json').read_text())
    manifest={'../raw/'+k:v for k,v in prior.items()}
    maps={}
    for k,(md5,start,width) in SOURCES.items():
        file=D/'raw'/k
        b=file.read_bytes()
        require(hashlib.md5(b).hexdigest()==md5,'ScienceDB MD5')
        manifest['raw/'+k]=dict(md5=md5,sha256=hashlib.sha256(b).hexdigest(),bytes=len(b))
        a=decode(file)[0]['__function_workspace__'][0,0].MCOS['arr'].ravel()[0]
        labels=['SLC Mode Bit Error Map after irradiation','Physical Cell Loccation','Layer#']
        require(all(any(isinstance(u,str) and u==s for u in a) for s in labels),'title and axes')
        markers=[];by_layer=[]
        for index in range(128):
            j=start+24*index;layer=128-index
            x,y=a[j:j+2]
            require(x.shape==y.shape==(width,) and np.array_equal(x,np.arange(10000,10000+width)),'coordinates')
            require(np.all((y==layer)|np.isnan(y)),'marker convention')
            finite=x[~np.isnan(y)]
            markers.extend([[layer,int(column)] for column in finite])
            by_layer.append(len(finite))
        maps[k]=dict(shape=[128,width],layer_order='128..1',column_first=10000,column_last=9999+width,
                     missing='NaN',axes=labels,finite_points=len(markers),counts_layer_1_to_128=by_layer[::-1],
                     points=markers)
        del a
    require(len(manifest)==11,'11/11 roster')
    save('manifest.json',manifest)
    (D/'observed.json').write_text(json.dumps(maps,separators=(',',':'),allow_nan=False)+'\n')
    a,b=[set(map(tuple,r['points'])) for r in maps.values()];shared={p for p in a if p[1]<=47456}
    summary=dict(source='https://doi.org/10.57760/sciencedb.space.02792',version='V1',author='严强',
                 license='CC BY 4.0',acquired='2026-12-30T06:37+08:00',
                 verified_files=len(manifest),total_bytes=sum(r['bytes'] for r in manifest.values()),
                 supplement_bytes=sum(r['bytes'] for p,r in manifest.items() if p.startswith('raw/')),
                 maps={k:{q:a[q] for q in ('shape','finite_points','column_first','column_last')} for k,a in maps.items()},
                 common_domain=dict(column_first=10000,column_last=47456,first_markers=len(shared),second_markers=len(b),
                                    shared_markers=len(shared&b),first_only=len(shared-b),second_only=len(b-shared)),
                 supplemental_json_sha256=hashlib.sha256((D/'observed.json').read_bytes()).hexdigest())
    save('evidence.json',summary)
    print(json.dumps(summary,ensure_ascii=False))
if __name__=='__main__':run()
