"""Rebuild aggregate facts from a pinned, private local copy of the public BRAM dump.
No external code is imported from the archive. Default mode never accesses the network.
"""
from pathlib import Path
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile
from xml.etree import ElementTree as ET
from urllib.request import urlopen
import re,sys,argparse,json
HERE=Path(__file__).resolve().parent
REV='56b34b8b25097fbe9cbcf58b279a218d37e5362c'
REPO='behzadsalami/FPGA-BRAMs-Undervoltig-Study'
SOURCE='https://github.com/'+REPO+'/tree/'+REV
DEFAULT=HERE.parents[1]/'private-xinbench'/'BRAM-original'/(REV+'.zip')
SHA='595d29b7a8bc6dbe3cf9f958c90ec02521b8148fd6ff3345b6e09f68512dd461'
def save(name,obj):
    (HERE/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n')
def check(test,why):
    if not test:raise ValueError(why)
def sheets(data):
    table='{urn:oasis:names:tc:opendocument:xmlns:table:1.0}'
    with ZipFile(BytesIO(data))as z:
        doc=ET.fromstring(z.read('content.xml'))
    out={}
    for t in doc.iter(table+'table'):
        rows=[]
        for row in t.iter(table+'table-row'):
            r=[]
            for c in row:
                r+=[''.join(c.itertext())]*min(16,int(c.get(table+'number-columns-repeated','1')))
            rows.append(r)
        out[t.get(table+'name')]=rows
    return out
def facts(data):
    check(sha256(data).hexdigest()==SHA,'Unexpected ZIP, inspect before use')
    z=ZipFile(BytesIO(data))
    check(z.comment.decode()==REV,'commit')
    fs={p.split('/',1)[1]:z.read(p)for p in z.namelist()if not p.endswith('/')}
    manifest=dict(repo=SOURCE,sha256=SHA,zip_bytes=len(data),original_last_push_utc='2019-02-22T15:20:02Z',
                  access_checked_date_local='2026-12-30',license=None,
                  doi='https://doi.org/10.1109/MICRO.2018.00064',
                  files={k:[len(v),sha256(v).hexdigest()]for k,v in fs.items()})
    for b in ('ZC702','KC705-A'):
        prefix='Fault Characterization/'+b+'/'
        check([n[len(prefix):]for n in fs if n.startswith(prefix)]==['empty'],'unexpected new data')
    out={}
    for b,size,v0 in [('KC705-B',890,590),('VC707',2060,600)]:
        sub={n.rsplit('/',1)[1]:f for n,f in fs.items()if n.startswith('Fault Characterization/'+b+'/')}
        t=sheets(next(f for n,f in sub.items()if n.endswith('.ods')))
        info=t['Information']; plan=t['Floorplan'][1:]; totals=t['#Faults']
        check(int(info[5][1])==len(plan)==size and [int(x[0])for x in plan]==list(range(size)),b)
        check(len({(int(r[1]),int(r[2]))for r in plan})==size,'duplicate floorplan')
        result=out[b]=dict(segments=size,ODS_label=info[0][1],family=info[2][1],node=info[7][1],nominal=info[4][1],
                           floorplan_unique=len(plan),calibration=[],hidden=[])
        prev=None
        for j,mv in enumerate(range(v0,v0-61,-10)):
            f=b.replace('-','')+'-'+format(mv/1000,'.2f')+'.bin'
            raw=sub[f]
            check(len(raw)==4096*size and re.fullmatch(b'[A-F0-9]+',raw),f)
            check(raw[::4]==raw[2::4] and raw[1::4]==raw[3::4],f+' byte mismatch')
            errs={}
            for m in re.finditer(b'[^F]',raw):
                i=m.start()//4;errs[i]=int(raw[i*4:i*4+2],16)^255
            flips={8*i+k for i,v in errs.items()for k in range(8)if v>>k&1}
            count=[0]*size
            for pos in flips: count[pos//8192]+=1
            check(round(float(re.search(r'0\.\d+',totals[0][j+1]).group())*1000)==mv,f+' bad voltage')
            check(2*len(flips)==int(totals[1][j+1]),f+' ODS disagreement')
            rec=dict(mV=mv,ods_zero_bits=int(totals[1][j+1]),paired_errors=len(flips),affected_records=len(errs),
                     affected_segments=sum(x>0 for x in count),gained=len(flips-prev)if j else None,
                     disappeared=len(prev-flips)if j else None,by_segment={str(i):n for i,n in enumerate(count)if n})
            if b=='VC707' and mv==560:
                rec['mask204']=[[i%1024,v]for i,v in errs.items()if i//1024==204]
            result['calibration' if j<5 else 'hidden'].append(rec)
            prev=flips
    return out,manifest
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive',type=Path,default=DEFAULT)
    p.add_argument('--fetch',action='store_true')
    p.add_argument('--write',action='store_true')
    a=p.parse_args()
    if a.fetch and not a.archive.exists():
        with urlopen('https://codeload.github.com/'+REPO+'/zip/'+REV,timeout=90)as response:
            data=response.read(4_000_000)
        facts(data)
        a.archive.parent.mkdir(exist_ok=True,parents=True)
        with a.archive.open('xb')as fp:fp.write(data)
    out,manifest=facts(a.archive.read_bytes())
    for name,obj in [('facts.json',out),('manifest.json',manifest)]:
        if a.write:save(name,obj)
        else:check(json.loads((HERE/name).read_bytes())==obj,'mismatch '+name)
    for b,r in out.items():
        print(b,'mV, ODS zero bits, paired errors, affected segments, disappeared')
        for v in r['calibration']+r['hidden']:print(*(v[k] for k in ['mV','ods_zero_bits','paired_errors','affected_segments','disappeared']))
