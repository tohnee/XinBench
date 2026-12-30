"""Strengthen the exact zero-tolerance contract at offline import without changing the sealed grader."""
import json
from decimal import Decimal
from engine.common import bad,unique
def checked(grader,k,answer):
    result=grader(k,answer)
    if k['kind']!='exact' or not result.get('passed') or k.get('tol',0)!=0:return result
    # Decimal subtraction can underflow when a non-zero number is extremely close to zero.
    # Direct equality is independent of context precision and exponent bounds.
    try:
        a=json.loads(answer,parse_float=Decimal,parse_constant=bad,object_pairs_hook=unique)
        ok=type(a)==list and len(a)==len(k['answer']) and all(
            type(x)is str and x==y if type(y)is str else
            type(x) in (Decimal,int) and Decimal(x)==Decimal(str(y)) for x,y in zip(a,k['answer']))
    except (TypeError,ValueError,RecursionError,ArithmeticError):
        ok=False
    if ok:return result
    return dict(result,passed=False,reason='exact_value',quality=0,**({'strict':False}if 'strict'in result else {}))
