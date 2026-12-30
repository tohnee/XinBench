"""Exact contract: a single JSON array. Reject bool, NaN, excess fields, wrappers, coercions."""
from decimal import Decimal
import json
from .common import *
def evaluate(case,text):
    try:
        r=json.loads(text,parse_constant=bad,parse_float=Decimal,object_pairs_hook=unique)
        ref=case['answer'];tol=Decimal(str(case.get('tol',0)))
        if type(r)!=list or len(r)!=len(ref):return False,'shape'
        for a,b in zip(r,ref):
            if type(b)==str:
                if type(a)!=str or a!=b:return False,'value'
            else:
                if type(a) not in (int,Decimal) or not Decimal(a).is_finite():return False,'type'
                if abs(Decimal(a)-Decimal(str(b)))>tol:return False,'value'
        return True,'correct'
    except (TypeError,ValueError,RecursionError,ArithmeticError):return False,'format'
def controls(case):
    ref=case['answer'];n=0
    if case.get('format')=='portfolio':
        pos=assess(case,pack(ref));require(pos['optimal'] and pos['passed'])
        for x in ([],None,{},[True]*len(ref),ref+[0],ref[:-1],['0']*len(ref),[99999]*len(ref)):
            require(assess(case,pack(x))['reason']=='infeasible');n+=1
        u=case['utilities'];require(len(set(u.values()))>=10 and all(type(y)==int for y in u.values()))
        require(not assess(case,'['+min(u,key=u.get)+']')['passed'])
        return n+1
    require(evaluate(case,pack(ref))[0])
    for candidate in ([],None,{},[True]*len(ref),ref+[0],ref[:-1]):
        require(not evaluate(case,pack(candidate))[0]);n+=1
    for i in range(len(ref)):
        for alt in [True,None,(ref[i]+'!') if type(ref[i])==str else ref[i]+2]:
            t=ref.copy();t[i]=alt;require(not evaluate(case,pack(t))[0],case['id']);n+=1
    for s in ['NaN','[] []','\x60\x60\x60'+pack(ref).decode()+'\x60\x60\x60']:
        require(not evaluate(case,s)[0]);n+=1
    return n

def assess(case,text):
    """Enumerated objective uses integer utilities and weak-percentile tie handling."""
    if case.get('format','exact')=='exact':
        ok,reason=evaluate(case,text)
        return dict(passed=ok,reason=reason,quality=100*int(ok))
    require(case['format']=='portfolio')
    try:
        x=parse(text)
        if type(x)!=list or len(x)!=len(case['answer']) or any(type(i)!=int for i in x):bad()
        idx=','.join(map(str,x))
        if idx not in case['utilities']:bad()
    except (TypeError,ValueError,RecursionError):
        return dict(passed=False,quality=0,optimal=False,reason='infeasible')
    v=case['utilities'][idx];values=list(case['utilities'].values());best=max(values)
    count=sum(q<=v for q in values)
    ok=10*count>=9*len(values)
    return dict(passed=ok,reason='top_decile' if ok else 'below_decile',quality=round(100*count/len(values),5),utility=v,optimal=(v==best),best=best,regret=best-v,
                tied=values.count(v),n=len(values),strictly_better=len(values)-count)
