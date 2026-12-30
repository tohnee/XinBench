"""Reduce four pre-existing NBS public catalog snapshots into a task-scoped manifest."""
import hashlib, json, pathlib, sys
from urllib.parse import parse_qs,urlparse
here=pathlib.Path(__file__).resolve().parent
sources=here.parent.parent/'output'/'Memory-Landscape-20261229'/'evidence'/'nbsdc'
plans={'sem':('687cedcd195d26269b0d2630',11),'gaa':('6a15c38ef175604afc64c641',13),
       'nand':('694c0e15195d261fbbe14dd0',112),'amr':('69da701bf175606608eb24bf',11)}
def generate(base=sources):
 result={}
 for key,(ident,nodeid) in plans.items():
  raw=(base/(ident+'.json')).read_bytes()
  obj=json.loads(raw)
  assert obj['id']==ident
  allnodes={int(parse_qs(urlparse(n['source']).query)['pid'][0]):n for n in obj['tree']}
  sub=allnodes[nodeid]
  assert len(sub['first'])==sub['total']
  names={str(child['treeId']):child['fileName']for parent in obj['tree']for child in parent['first']if not child['isFile']}
  mandatory={f['fileName']:f['size'] for f in sub['first'] if f['isFile']}
  spec=dict(id=ident,name=obj['dataInfoMap']['dataSetCnName'],public='https://nbsdc.cn/general/dataDetail?id='+ident+'&type=1',
            source_sha256=hashlib.sha256(raw).hexdigest(),listed_total_files=int(obj['dataStorageSizeMap']['filesNum']),
            scope=names.get(str(nodeid)),tree_url=sub['source'],required=mandatory,
            other_listed={f['fileName']:f['size']for pid,n in allnodes.items() if pid!=nodeid for f in n['first']if f['isFile']})
  if key=='sem':
   images,=[x for x in sub['first']if not x['isFile']]
   spec['images']={'folder':images['fileName'],'count':images['size'],'extension':obj['dataInfoMap']['dataFormat'].split('；')[0]}
  result[key]=spec
 return result
if __name__=='__main__':
 out=here/'manifest.json'
 encoded=json.dumps(generate(pathlib.Path(sys.argv[1]) if len(sys.argv)>1 else sources),ensure_ascii=False,indent=2)+'\n'
 if out.exists():
  if out.read_text()!=encoded:raise SystemExit('Source manifest changed. Existing baseline was left intact.')
 else:out.write_text(encoded)
 print('OK',hashlib.sha256(encoded.encode()).hexdigest())
