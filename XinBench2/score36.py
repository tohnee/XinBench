"""Offline scoring for an independent submission. Does not infer request identity or call a provider."""
import argparse,json
from pathlib import Path
import exam
import lab.score
from engine.common import require,parse,sha,pack,read,ROOT
from statistics import median
def summarize(rows):
    n=len(rows)
    ok=sum(x['passed']is True for x in rows)
    unknown=sum(x['passed']is None for x in rows)
    hit=sum(x['strict']is True for x in rows)
    return dict(n=n,passed=ok,failed=n-unknown-ok,missing=unknown,strict=hit,
                pass_fraction=None if unknown else ok/n,strict_fraction=None if unknown else hit/n)
def score36(streams):
    data=exam.cases()
    extra={q['id']:q for _,qs in lab.score.labs().values()for q in qs}
    keys={**data,**extra}
    require(len(keys)==36)
    answers={}
    for f in streams:
        for raw in f:
            require(len(raw)<=1048576,'line too long')
            x=parse(raw)
            require(type(x)is dict and set(x)=={'id','answer'}and type(x['id'])is str and type(x['answer'])is str,'expected id and raw answer string')
            require(x['id']in keys and x['id']not in answers,'unexpected or duplicate ID')
            answers[x['id']]=x['answer']
    def payload(part):
        return [pack(dict(id=i,answer=answers[i])) for i in part if i in answers]
    core=exam.score(payload(data))['rows']
    ext=lab.score.external(payload(extra))['rows']
    rows=core+ext
    for r in rows:
        i=r['id'];k=keys[i];r.update(family=k['family'],kind=k['kind'],strict=r.get('exact_or_optimal',r.get('strict')),
                      answer_sha256=sha(answers[i].encode()) if i in answers else None)
        if 'utility'in r:
            optimum=r['best'];med=median(k['utilities'].values())
            r.update(rank_min=1+r['strictly_better'],rank_max=r['strictly_better']+r['tied'],
                normalized_loss=round(r['regret']/(optimum-med),6) if optimum!=med else None)
    return dict(version='XinBench 2.0',scope='offline output comparison only, no provenance claim',
          overall=summarize(rows),core=summarize(core),lab=summarize(ext),
          families={family:summarize([r for r in rows if r['family']==family])for family in sorted({k['family']for k in keys.values()})},
          hidden_decisions=summarize([r for r in rows if r['kind']=='blind']),rows=rows)
if __name__=='__main__':
    from contextlib import ExitStack
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('files',nargs='+',type=Path)
    args=parser.parse_args()
    with ExitStack()as stack:
        out=score36([stack.enter_context(f.open('rb'))for f in args.files])
    print(json.dumps(out,ensure_ascii=False,allow_nan=False,indent=2))
