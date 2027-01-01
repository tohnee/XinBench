from pathlib import Path
import sys, json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'XinBench3'))
import bench
i,a,public=json.load(sys.stdin)
r=bench.evaluate(i,a,not public)
print(json.dumps({'pass':r['passed'],'feedback':r['feedback']},ensure_ascii=False))
