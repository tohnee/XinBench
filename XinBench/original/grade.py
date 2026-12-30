"""Offline grader CLI. No calls to a model. No execution of model-authored scripts."""
import sys, os, json, hashlib, time
from pathlib import Path
HERE=Path(__file__).resolve().parent
PY=HERE.parents[1]/'dram-bench/.venv/bin/python'
if Path(sys.prefix)!=PY.parent.parent:
    if not PY.is_file():
        print(json.dumps(dict(passed=None,score=None,status='missing_runtime')))
        sys.exit(2)
    os.execv(PY,[str(PY),'-B',str(HERE/'grade.py'),*sys.argv[1:]])
def score(k,p):
    from bridge import BASE, TASKS, SIL, QA, card, panel, workspace, make, sha, source
    from control import setup,native
    p=Path(p).resolve()
    if k not in TASKS: raise ValueError('unknown ID')
    row=next(x for x in map(json.loads,(BASE/'dispatch.jsonl').read_text().splitlines()) if x['id']==k)
    ctrl=BASE/'controls'/(k+'.json')
    if not ctrl.is_file():return dict(status='pending_control_or_tool',reason=row['blocked'])
    control=source.load(ctrl)
    if not control['ok']:return dict(status='blocked_control',reason=control['blocker'])
    if sha(row['prompt'])!=control['prompt_sha256'] or row['prompt_sha256']!=make(k)['prompt_sha256']:raise RuntimeError('prompt mismatch')
    answer=p.read_bytes()
    if len(answer)>3_000_000:return dict(status='invalid_output',reason='oversize')
    raw=answer.decode()
    c=card(k)
    setup()
    try:
        body=workspace.submission('silicon/'+k,c,raw) if k in SIL else panel.answer(c,raw)
        if k in SIL and (not body or not set(body)<=set(source.public(c)['paths'])): raise ValueError('undeclared edit')
    except (ValueError,TypeError,UnicodeError,RecursionError) as e:
        return dict(status='invalid_output',reason=type(e).__name__)
    try:
        if control.get('execution')=='linux_openroad':
            from linux_road import evaluate
            r=evaluate(c,body)
        else:
            r=native.evaluate(c,body)
    except native.Blocked as e:
        return dict(status=str(e))
    r.pop('detail',None)
    r.update(answer_sha256=sha(answer),prompt_sha256=row['prompt_sha256'],control_sha256=sha(ctrl.read_bytes()))
    if k in QA and r['status']=='metric':
        r.update(passed=r['dual_pass'],score=float(r['dual_pass']),score_type='lexical_dual_pass',bleu2=r['value'],threshold='BLEU-2 > 0.40 AND ROUGE-2 > 0.40')
    elif r['status']=='verdict' and type(r.get('passed'))==bool:
        r.update(score=float(r['passed']),score_type='upstream_verdict')
    return r
if __name__=='__main__':
    t=time.monotonic()
    out=dict(passed=None,score=None)
    try:
        k,p=sys.argv[1:]
        out.update(id=k)
        out.update(score(k,p))
    except Exception as e:
        out.update(status='infrastructure_error',reason=f'{type(e).__name__}: {str(e)[:180]}')
    out.update(seconds=round(time.monotonic()-t,3))
    print(json.dumps(out,ensure_ascii=False,allow_nan=False))
