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
    require(evaluate(case,pack(ref))[0])
    for candidate in ([],None,{},[True]*len(ref),ref+[0],ref[:-1]):
        require(not evaluate(case,pack(candidate))[0]);n+=1
    for i in range(len(ref)):
        for alt in [True,None,(ref[i]+'!') if type(ref[i])==str else ref[i]+2]:
            t=ref.copy();t[i]=alt;require(not evaluate(case,pack(t))[0],case['id']);n+=1
    for s in ['NaN','[] []','\x60\x60\x60'+pack(ref).decode()+'\x60\x60\x60']:
        require(not evaluate(case,s)[0]);n+=1
    return n
