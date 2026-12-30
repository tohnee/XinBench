"""Supplemental PHM checks. Offline unless --extract is requested."""
from make import *
sys.path.insert(0,str(root.parent))
from engine.grade import controls
facts=json.loads((root/'summary.json').read_text())
items=json.loads((root/'items.json').read_text())
assert items==build(facts)
assert [item['answer']for item in items]==[[11,3663,88.38,27.27,23.15,-412.23],[4,902.64,831.01,'Y',35186.46]]
if '--extract' in sys.argv:
 assert extract()==facts
 data=read(files[1])
 def error(data,models):
  return rd(sum((D(row["AVG_REMOVAL_RATE"])-models[row["STAGE"]])**2 for row in data)/len(data))
 cleaned=[row for row in data if D(row['AVG_REMOVAL_RATE'])<200]
 x={'A':90,'B':90}
 assert (len(data),len(cleaned),error(cleaned,x),error(cleaned,{'A':100,'B':80}),error(data,x))==(1981,1977,902.64,831.01,35186.46)
print('PHM16 OK',len(items),'negative controls rejected',sum(controls(r)for r in items))
import ion
agg=json.loads((root/'ion_summary.json').read_text())
ion_cases=json.loads((root/'ion_items.json').read_text())
assert ion_cases==ion.build(agg)
assert [r['answer']for r in ion_cases]==[[39820,17080,5328,13.38,13.77,38.98],[8,9,2,5,15,7]]
if '--extract' in sys.argv:assert ion.extract()==agg
blocked=[i for i,n in enumerate(agg['joint'],1)if n>=70]
trig=[i for i in range(3,21)if len(set(blocked).intersection([i-2,i-1,i]))>=2]
assert trig==[5,6,7,8,9,10,11,14,15]
print('PHM18 OK',len(ion_cases),'negative controls rejected',sum(controls(r)for r in ion_cases))
