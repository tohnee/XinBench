"""Recompute scores from immutable post-layout job measurements with the upstream function.
Requires zstandard. Does not call EDA binaries or evaluate any submission code."""
import sys,hashlib,io,zipfile,tarfile,tempfile,tomllib,statistics,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
import platform
if sys.platform=='darwin' and platform.machine()=='arm64' and sys.version_info[:2]==(3,12):
    sys.path.insert(0,str(ROOT/'upstream/mac_arm64'))
def check(v):
    if not v:raise ValueError('layout provenance or score mismatch')
def hash_bytes(b):return hashlib.sha256(b).hexdigest()
def audit():
    with tempfile.TemporaryDirectory() as tmp,zipfile.ZipFile(ROOT/'upstream/inputs.zip') as z:
        blob=z.read('ICLayout/evaluator.tgz')
        check(hash_bytes(blob)=='697b9489e39c4bbe4981c48f4efbc4f9424996235498e255885a827a9872f0dc')
        with tarfile.open(fileobj=io.BytesIO(blob)) as ar:
            for m in ar:
                if m.isfile() and '/benchmarking/' in m.name and m.name.endswith('.py'):
                    name=Path(*Path(m.name).parts[1:])
                    check(name.parts[0]=='benchmarking' and '..' not in name.parts)
                    dest=Path(tmp)/name;dest.parent.mkdir(exist_ok=True,parents=True);dest.write_bytes(ar.extractfile(m).read())
        sys.path.insert(0,tmp)
        from benchmarking.evaluation import parse_evaluation
        from benchmarking.evaluation.scoring import score_layout
        scores=[];measure_count=0
        for top in ['cell_6t','sense_amp','write_driver']:
            path=ROOT/'layout/post'/top/'summary.json'
            v=json.loads(path.read_bytes())
            b=z.read('ICLayout/tasks/freepdk45/OpenRAM/cases/'+top+'/case.toml')
            check(hash_bytes(b)==v['case_sha256'])
            for k,h in v['adapters'].items():
                check(hash_bytes((Path(tmp)/'benchmarking'/k).read_bytes())==h)
            spec=tomllib.loads(b.decode())
            check(v['id']==spec['id'])
            plan=parse_evaluation(json.dumps(spec['task']['evaluation']).encode(),file_format='json')
            check(v['source_nominal']['measurements']==plan.pre_layout['source_nominal']['measurements']==v['frozen_baseline'])
            measure_count+=len(v['frozen_baseline'])
            scored=score_layout(plan,v['jobs'])
            check(scored==v['score'])
            print(top,scored['value'],scored['components']);scores.append(scored['value'])
        print('measurements',measure_count,'mean',statistics.mean(scores))
if __name__=='__main__':audit()
