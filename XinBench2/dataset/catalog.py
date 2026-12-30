"""Read only the public catalogue and public file listing."""
from pathlib import Path
import json,concurrent.futures,requests,hashlib,datetime
root=Path(__file__).resolve().parent
def get(obj):
    key,t=obj; out=root/(key+'.json')
    v=requests.get('https://nbsdc.cn/api/general/searchDataDetail?id='+t['id'],timeout=32).json()['result']
    data={k:v.get(k) for k in ('id','dataBaoShiMap','dataStrategyMap','dataStorageSizeMap','dataInfoMap','updateTime')}
    data['page']=t['public'];data['checked']=datetime.datetime.now(datetime.timezone.utc).isoformat()
    data['tree_url']=t['tree_url']
    v=requests.get(t['tree_url'],timeout=32).json()['data']
    data['list']=[{k:z.get(k)for k in ('fileName','isFile','size')} for z in v['list']]
    print(key,str(data['dataInfoMap'].get('contentCn',''))[:310],data['dataBaoShiMap'],[z['fileName']for z in data['list']][:3])
    out.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
if __name__=='__main__':
    m=json.loads((root/'manifest.json').read_bytes())
    with concurrent.futures.ThreadPoolExecutor(3) as e:list(e.map(get,[(k,m[k]) for k in ('sem','gaa','nand')]))
