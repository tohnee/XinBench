"""Read and pin public inputs for the three non-NBS tracks. No portal credentials."""
import sys, io, xml.etree.ElementTree as ET, pathlib, zipfile, hashlib, json, urllib.request
base=pathlib.Path(__file__).resolve().parent
cache=pathlib.Path(sys.argv[1]) if len(sys.argv)>1 else pathlib.Path('/private/tmp/xin-fab')
cache.mkdir(parents=True,exist_ok=True)
def get(name,url,sha):
 p=cache/name
 if not p.exists():
  raw=urllib.request.urlopen(url,timeout=120).read()
  assert hashlib.sha256(raw).hexdigest()==sha
  p.write_bytes(raw)
 assert hashlib.sha256(p.read_bytes()).hexdigest()==sha
 return p
src='https://raw.githubusercontent.com/kwoo-lee/SMAT2022/6b61c7f9c38c8894f57bacc5e83d119711b6e1e6/General%20Data/dataset%201/SMAT_2022_Model_Data_-_HVLM.xlsx'
z=zipfile.ZipFile(get('smat.xlsx',src,'59080d429a104a615229ef0824ce08b89ac4680fa5725ac4743f56ded92812a5'))
s=[el.findtext('{*}t')for el in ET.fromstring(z.read('xl/sharedStrings.xml'))]
def table(i):
 return [[s[int(el.findtext('{*}v'))] if el.get("t")=='s' else el.findtext('{*}v')for el in row]for row in ET.fromstring(z.read('xl/worksheets/sheet%d.xml'%i)).findall('.//{*}row')]
v=table(8)[1];assert v[0]=='OHTV0'
rail=[list(map(int,[a.rsplit('_',1)[-1],b.rsplit('_',1)[-1],speed]))for _,_,bay,a,b,speed,_ in table(3)[1:]if bay=='A10']
edges=[(a,b,m)for a,b,m in rail if 18<=a<=35 and 18<=b<=35]
r=zipfile.ZipFile(get('secom2.zip','https://archive.ics.uci.edu/static/public/179/secom.zip','eea568baf3c2229096d7d294cf0b096b5502bd96d92c0b80a65b84714059be8e'))
x=[r.split()for r in r.read('secom.data').decode().splitlines()]
y=[int(row.split()[0])for row in r.read('secom_labels.data').decode().splitlines()]
assert len(x)==len(y)==1567 and all(len(row)==590 for row in x) and y.count(1)==104
data={'vehicle':list(map(int,v[1:])),'rail':edges,'SECOM':[[i,x[i-1][0],x[i-1][72],y[i-1]]for i in [*range(1,17),*range(227,245)]]}
raw=json.dumps(data,ensure_ascii=False,indent=1)+'\n'
out=base/'facts.json'
if out.exists(): assert raw==out.read_text(encoding='utf8')
else:out.write_text(raw,encoding='utf8')
print('OK',data['vehicle'],data['rail'])
