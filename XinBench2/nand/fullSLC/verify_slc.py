"""Recheck all eleven archives and decode supplement doubles directly, without SciPy."""
from pathlib import Path
import json,hashlib,sys,math
from collections import Counter
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
from verify import mat,doubles,need
def audit():
    files=json.loads((D/'manifest.json').read_text())
    prior=json.loads((D.parent/'manifest.json').read_text())
    evidence=json.loads((D/'evidence.json').read_text())
    raw=(D/'observed.json').read_bytes()
    need(evidence['supplemental_json_sha256']==hashlib.sha256(raw).hexdigest(),'numeric table binding')
    maps=json.loads(raw)
    need(len(files)==11 and len(prior)==9 and len(maps)==2,'roster')
    roster={'../raw/'+n for n in prior}|{'raw/Bit_Error_Map_Cl_SLC.fig','raw/Bit_Error_Map_Cl_SLC_1.fig'}
    need(set(files)==roster,'file paths')
    for n,h in files.items():
        data=(D/n).read_bytes()
        need(len(data)==h['bytes'] and hashlib.md5(data).hexdigest()==h['md5'] and hashlib.sha256(data).hexdigest()==h['sha256'],n)
        if n.startswith('../raw/'):need(prior[Path(n).name]==h,'original snapshot')
    need(sum(v['bytes'] for v in files.values())==evidence['total_bytes'],'byte count')
    sets=[]
    for name,width in [('Bit_Error_Map_Cl_SLC.fig',40001),('Bit_Error_Map_Cl_SLC_1.fig',37457)]:
        v=maps[name];h=files['raw/'+name]
        need(v['shape']==[128,width] and v['column_first']==10000 and v['column_last']==9999+width,'map window')
        stream=mat(D/'raw'/name,h);r=doubles(stream,width);coords=[];counts=Counter()
        for layer in range(128,0,-1):
            x,y=next(r),next(r)
            for i,(cx,cy) in enumerate(zip(x,y)):
                need(cx==i+10000,'physical cell coordinate')
                if math.isnan(cy):continue
                need(cy==layer,'unexpected non-layer value')
                coords.append([int(cy),int(cx)]);counts[layer]+=1
        need(next(r,None) is None,'extra coordinate array')
        need(coords==v['points'] and len(coords)==v['finite_points'],'sparse points')
        need([counts[i] for i in range(1,129)]==v['counts_layer_1_to_128'],'per layer')
        sets.append(set(map(tuple,coords)))
        print(name,'verified',v['shape'],len(coords),'finite points')
        del r,stream
    a,b=sets;common={t for t in a if t[1]<=47456};s=evidence['common_domain']
    need(len(a&b)==s['shared_markers'] and len(common-b)==s['first_only'] and len(b-a)==s['second_only'],'overlap')
    print('11 of 11 MD5, SHA256, lengths verified',evidence['total_bytes'])
    print('common window',s)
if __name__=='__main__':audit()
