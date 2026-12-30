"""PHM 2018 anonymous public tar prefix; local parsing only unless --fetch is requested."""
from pathlib import Path
from decimal import Decimal as D,ROUND_HALF_UP
from collections import Counter
import math,itertools,hashlib,sys,csv,io,json,tarfile
root=Path(__file__).resolve().parent
tmp=Path('/private/tmp/xin-fab/phm18.first4M')
sha='2c0aec56c8f868298a8307cbf06d3ff32c7a7154d77d03a58120022dccb17f10'
url='https://drive.google.com/open?id=15Jx9Scq9FqpIGn8jbAQB_lcHSXvIoPzb'
def fetch():
 import requests
 from bs4 import BeautifulSoup
 with requests.Session() as s:
  resp=s.get(url.replace('open?id=', 'uc?export=download&id='),timeout=25)
  resp.raise_for_status()
  form=BeautifulSoup(resp.text,'html.parser').select_one('#download-form')
  if not form or form['action']!='https://drive.usercontent.google.com/download':raise RuntimeError('Unexpected public download form')
  params={x["name"]:x.get("value","")for x in form.select("input[name]")}
  with s.get(form['action'],params=params,headers={'Range':'bytes=0-4194303'},stream=True,timeout=(20,90))as f:
   assert f.status_code==206
   data=f.raw.read(4194304)
   assert hashlib.sha256(data).hexdigest()==sha
   tmp.parent.mkdir(parents=True,exist_ok=True)
   tmp.write_bytes(data)
def extract():
 assert tmp.stat().st_size==4194304 and hashlib.sha256(tmp.read_bytes()).hexdigest()==sha
 with tarfile.open(tmp,'r|gz')as f:
  e=next(x for x in f if x.isfile()and x.name.endswith('.csv'))
  assert e.name=='phm_data_challenge_2018/test/04_M01_DC_test.csv'
  rs=list(itertools.islice(csv.DictReader(l.decode('ascii')for l in f.extractfile(e)),10001))
 assert len(rs)==10001 and len(rs[0])==24
 deltas=[int(y['time'])-int(x['time'])for x,y in zip(rs,rs[1:])]
 assert min(deltas)>0
 buckets=Counter((min(dt,7),int(D(r['FLOWCOOLPRESSURE'])<-1))for r,dt in zip(rs,deltas))
 hist=[[k,buckets[k,0]+buckets[k,1],buckets[k,1]]for k in sorted({k for k,m in buckets})]
 blocks=[]
 for start in range(0,10000,500):
  data=rs[start:start+500]
  joint=sum(D(r['FLOWCOOLPRESSURE'])<-1 and D(r['FLOWCOOLFLOWRATE'])<-1 for r in data)
  blocks.append(joint)
 return dict(elapsed=sum(deltas),hist=hist,joint=blocks)
def rd(v):return float(v.quantize(D('0.01'),rounding=ROUND_HALF_UP))
def build(summary):
 items=[]
 def add(n,p,ans,prov):
  items.append(dict(id='PHM-ION18-%02d'%n,tier='P1',source='PHM 2018 Ion Mill 公开传感器片段',kind='实测',family='phm_ion18_tool04',prompt=p+'\n仅输出一个一维 JSON 数组，不带单位，不附解释。',answer=ans,tol=0,provenance=url+' PHM 2018 官方包首4 MiB，04_M01_DC_test.csv 前段，'+prov+' 仅用重算后的统计量，无 TTF 真值，非官方评分。'))
 h=summary['hist']; t=summary['elapsed']
 valid=sum(a*b for a,b,c in h if a<7)
 low=sum(a*c for a,b,c in h if a<7)
 naive=sum(z[2]for z in h)
 table='\n'.join(f"{a if a!=7 else '>6'} {b} {c}"for a,b,c in h)
 add(1,f"""一段匿名离子铣削设备时序的首尾跨度为 {t} 个时间单位。相邻点的间隔被汇总如下，列是间隔长度、间隔数、左端冷却压力信号低于 -1 的间隔数。
{table}
仅长度不超过6的间隔有效，在每个有效间隔内压力用左端值保持。长间隔全部剔除。输出[有效时间,被剔除的时间,有效段内低值持续时间,低值时间占有效时间的百分数,未过滤前按左端样本等权估计的低值百分数,未过滤样本等权百分数减有效时间加权百分数的差（基点）]。1个百分点为100基点。中途不舍入，最终后三项四舍五入两位。""",
 [valid,t-valid,low,rd(D(100)*low/valid),rd(D(100)*naive/10000),rd(D(10000)*(D(naive)/10000-D(low)/valid))],'10001条时间点组成10000个相邻间隔。')
 j=summary['joint'];flags=[z>=70 for z in j]
 triggers=[i+1 for i in range(2,len(j)) if sum(flags[i-2:i+1])>=2]
 segments=[list(g)for _,g in itertools.groupby(enumerate(triggers),key=lambda x:x[1]-x[0])]
 add(2,f"""按采集顺序把离子铣削机台记录切分为不相交的20个窗口，每窗500条。冷却压力与冷却流量两个匿名信号同时小于 -1 的条数，按窗口1至20排列如下。
{' '.join(map(str,j))}
窗口内同时低值比例达到14%时标为异常窗。从窗口3开始，若本窗及前两窗内至少两窗异常，本窗发出告警。连续发出告警的窗口合并成一次事件，中断一窗即分开。输出[异常窗总数,发出告警的窗数,合并后事件数,首次告警的窗口序号,最后一次事件的末窗口序号,最长事件的窗口数]。只按上述规则统计，不把告警当作设备实际失效。""",
 [sum(flags),len(triggers),len(segments),min(triggers),max(triggers),max(map(len,segments))],'前10000条等长分块，匿名信号取值与阈值不带原物理单位。')
 return items
if __name__=='__main__':
 p=root/'ion_summary.json'
 if '--fetch' in sys.argv and not tmp.exists():fetch()
 if '--extract' in sys.argv or '--fetch' in sys.argv:
  s=extract()
  if p.exists(): assert s==json.loads(p.read_text())
  else:p.write_text(json.dumps(s,indent=2)+'\n')
 items=build(json.loads(p.read_text()))
 out=root/'ion_items.json'
 if out.exists():assert items==json.loads(out.read_text())
 else:out.write_text(json.dumps(items,ensure_ascii=False,indent=2)+'\n')
 print([x['answer']for x in items])
