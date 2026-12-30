"""Mirror-to-aggregates recipe for the PHM 2016 supplemental slice. No remote call unless explicitly requested."""
from pathlib import Path
from decimal import Decimal as D,ROUND_HALF_UP
from collections import Counter,defaultdict
import hashlib, base64, csv,json,io,sys,urllib.request
root=Path(__file__).resolve().parent
cache=Path('/private/tmp/xin-fab')
origin='https://github.com/MaheshikaWalpola/KGPortal/tree/0a79c0da02bc1cc4bd29cb0bf5c54884f6c444de/data'
files=[
 ('CMP-training-000.csv','618b3c628adc464d38080f6c742d4c46ac4e8c93','230c447e1d5c25ab5063c97aea34059179f09084300f3d7a8c17e3d1e3e35bfb'),
 ('CMP-training-removalrate.csv','fa53a6257a333433c4c48a493c8e42b8f0d2a5f9','5b22c120de02adb950b9162a4a40d2cb14ad4458751b3f9747da708ad1c78178')]
def read(spec):
 file,blob,digest=spec
 path=cache/file
 if path.exists():s=path.read_bytes()
 else:
  url='https://api.github.com/repos/MaheshikaWalpola/KGPortal/git/blobs/'+blob
  s=base64.b64decode(json.loads(urllib.request.urlopen(url,timeout=40).read())["content"])
 assert hashlib.sha256(s).hexdigest()==digest
 assert hashlib.sha1(b'blob %d\0'%len(s)+s).hexdigest()==blob
 return list(csv.DictReader(io.StringIO(s.decode('utf-8-sig'))))
def extract():
 sensors,table=map(read,files)
 def k(r):return r["WAFER_ID"],r["STAGE"]
 y={k(r):D(r['AVG_REMOVAL_RATE']) for r in table}
 n=Counter(map(k,sensors))
 assert len(y)==len(table)==1981 and len(n)==11 and n.keys()<=y.keys() and len(sensors)==3663
 bins=defaultdict(lambda:[0,0,0])
 for key,count in n.items():
  label=key[1]+('H' if y[key]>=100 else 'L')
  bins[label][0]+=1;bins[label][1]+=count;bins[label][2]+=y[key]
 stats=defaultdict(lambda:[0,0,0])
 for (_,step),rate in y.items():
  label=step+('Q'if rate>=200 else 'R')
  stats[label][0]+=1;stats[label][1]+=rate;stats[label][2]+=rate**2
 return {n:{k:list(map(str,x[k])) for k in sorted(x)} for n,x in [('group',bins),('moments',stats)]}
def fmt(rows):
 return '\n'.join(k+' '+' '.join(v)for k,v in rows.items())
def rd(x,places=2):return float(x.quantize(D(1).scaleb(-places),rounding=ROUND_HALF_UP))
def build(f):
 items=[]
 def add(num,q,a,detail):
  items.append(dict(id='PHM-CMP16-%02d'%num,tier='P1',source='PHM 2016 CMP 训练集第三方镜像',kind='实测',family='phm_cmp16_mirror',
                    prompt=q+'\n仅输出一个一维 JSON 数组，不带单位，不附解释。',answer=a,tol=0,
                    provenance=origin+' '+detail+' 仅取匿名统计量。历史工艺数据镜像，无法与失效的赛事原包逐字节比对。'))
 g=f['group'];n,c,sums=map(sum,zip(*(list(map(D,v)) for v in g.values())))
 hn,hc,_=map(D,g['AH'])
 add(1,f"""对一段晶圆化学机械抛光过程作抽样偏差复核。传感器多行测量关联同一晶圆步骤的一份去除率。每个晶圆与步骤组合为一个样本。按步骤 A 或 B 与该去除率分层，H 为至少100，L 为低于100。未列层为空。
层 样本数 传感器记录数 逐样本去除率之和
{fmt(g)}
计算按样本等权的整体平均去除率、按样本等权的 H 占比、按传感器行等权的 H 占比。定义偏差为行等权占比减样本等权占比，以基点表示，1个百分点=100基点。输出[总样本数,总记录数,平均去除率,H样本百分数,H行百分数,有符号偏差基点]。中途不舍入，最后四项四舍五入到小数点后两位。""",
 [int(n),int(c),rd(sums/n),rd(100*hn/n),rd(100*hc/c),rd(10000*(hc/c-hn/n))],
 'CMP-training-000.csv 与 CMP-training-removalrate.csv 以 wafer+stage 多对一匹配，对配对成功的全部样本分层。')
 m=f['moments']
 groups={k:list(map(D,v))for k,v in m.items()}
 n=sum(t[0] for t in groups.values())
 def mse(data,pred):return sum(s2-2*pred[k[0]]*s+count*pred[k[0]]**2 for k,(count,s,s2)in data.items())/sum(t[0]for t in data.values())
 clean={k:v for k,v in groups.items() if k.endswith('R')}
 base={'A':90,'B':90}; alt={'A':100,'B':80}
 a,b=mse(clean,base),mse(clean,alt)
 add(2,f"""用训练集的充分统计量审计两个固定基线。按步骤 A、B 分层，后缀 Q 表示去除率 y≥200 暂需复核，R 为保留。未列组为空。列为分组、样本数 n、Σy、Σ(y²)，每样本是一个晶圆步骤。
{fmt(m)}
模型 X 两步都报90，模型 Y 在 A 报100，在 B 报80。所有 MSE 均逐样本等权，不能按组等权。输出[暂扣的Q样本数,保留集模型X的MSE,保留集模型Y的MSE,保留集较优模型的大写字母,恢复全部Q样本后模型X的MSE]。中间不舍入，最后MSE四舍五入两位。""",
 [int(n-sum(x[0]for x in clean.values())),rd(a),rd(b),'X'if a<b else 'Y',rd(mse(groups,base))],
 'CMP-training-removalrate.csv 全体训练标签按步骤与异常复核阈值汇总。自定义阈值不判断原数据有错。')
 return items
if __name__=='__main__':
 p=root/'summary.json'
 if '--extract' in sys.argv:
  v=extract()
  if p.exists(): assert v==json.loads(p.read_text())
  else:p.write_text(json.dumps(v,indent=2)+'\n')
 facts=json.loads(p.read_text())
 items=build(facts)
 encoded=json.dumps(items,ensure_ascii=False,indent=2)+'\n'
 target=root/'items.json'
 if target.exists(): assert target.read_text()==encoded
 else:target.write_text(encoded)
 for item in items:print(item['id'],item['answer'])
