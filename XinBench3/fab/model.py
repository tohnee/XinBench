"""Factual input tables are compact. Loss functions are benchmark policies, not device specifications."""
from itertools import permutations
from functools import lru_cache

CODES=('BIRA','PAIR','CODE','SPARE','RAIL','TRIM')
FIELDS={'BIRA':{'rows':(10,4),'cols':(10,2)},'PAIR':{'mate':(8,7),'phase':(8,3)},
        'CODE':{'mode':(16,3)}, 'SPARE':{'word':(4,3),'bit':(4,3)},
        'RAIL':{'b':(4,3),'c':(4,3),'d':(4,3),'phase':(3,3)},
        'TRIM':{'d':(6,2),'p':(6,2),'global':(4,4)}}
def illegal(code,a):
    fields=FIELDS[code]
    if type(a)!=dict or set(a)!=set(fields):return '字段须严格为 '+','.join(fields)
    for name,(length,top)in fields.items():
        v=a[name]
        if type(v)!=list or len(v)!=length or any(type(x)!=int or not 0<=x<=top for x in v):
            return f'{name} 须为 {length} 个 0..{top} 的 JSON 整数'
    if code=='BIRA':
        r,c=a['rows'],a['cols']
        if sum(r)>18 or sum(c)>9:return f'超全局预算，行 {sum(r)}/18，列 {sum(c)}/9'
        if max(sum(c[:5]),sum(c[5:]))>6:return '半区列预算超出'
        if any(x==y==2 for x,y in zip(c,c[1:])):return '相邻窗口不可同时双列'
    elif code=='PAIR':
        p=a['phase']
        if len(set(a['mate']))<8:return 'mate 必须是排列'
        if sum((0,1,1,2)[x]for x in p)>5:return '相移代价超过 5'
        if any(x==y!=0 for x,y in zip(p,p[1:])):return '相邻非零相移相同'
    elif code=='CODE':
        m=a['mode'];v=[(0,1,3,6)[x]for x in m]
        if sum(v)>34:return f'校验资源超支 {sum(v)}/34'
        if any(sum(v[i:i+4])>13 for i in range(0,16,4)):return '局部校验资源超支'
        if sum(x!=y for x,y in zip(m,m[1:]+m[:1]))>6:return '环上切换超过 6'
    elif code=='RAIL':
        if any(len(set(a[k]))<4 for k in 'bcd'):return '各通道须为排列'
        if sum(a['phase'])%4:return '相位和不对齐'
    elif code=='TRIM':
        if sum(abs(x-1) for x in a['d']+a['p'])>7:return '微调资源超支'
    return None

def repair_loss(n,hold):
    t=50 if hold else 18
    return 3*n+10*max(0,n-t)+45*(n>t)

def spare_cost(grid,w,b):
    return [sum(v for j,v in enumerate(row)if j!=4*(j//4)+b[j//4]) if i!=4*(i//4)+w[i//4] else 0
            for i,row in enumerate(grid)]

def rail_cost(table,ids,phase):
    # L1 deviation from balanced load plus accelerated cost on overloaded rails.
    total=0
    for j in range(4):
        x,y=zip(*(table[i][(j+k)%4]for i,k in zip(ids,phase)))
        dx,dy=sum(x)-18400,sum(y)-12980
        total+=abs(dx)+2*abs(dy)+5*max(0,dx-160)+6*max(0,dy-110)
    return total

def trim_loss(item,dd,pp,params):
    hot,slow,x,y=item;bd,bp,s,t=params
    d=53+5*bd+10*(dd-1)-10*s*slow+4*(t-2)*hot
    p=70+7*bp+14*(pp-1)+8*s*slow-4*(t-2)*hot
    return abs(d-x)+2*max(0,x-d)+abs(p-y)+3*max(0,y-p)+60*(x>d+20 or y>p+28)

def loss(code,a,table,hold=False):
    if code=='BIRA':
        pieces=[repair_loss(row[r+5*c],hold) for row,r,c in zip(table,a['rows'],a['cols'],strict=True)]
    elif code=='PAIR':
        pieces=[row[j][d] for row,j,d in zip(table,a['mate'],a['phase'],strict=True)]
    elif code=='CODE':
        pieces=[row[k]for row,k in zip(table,a['mode'],strict=True)]
    elif code=='SPARE':
        residual=spare_cost(table,a['word'],a['bit'])
        pieces=[v+2*max(0,v-22) for v in residual]
    elif code=='RAIL':
        pieces=[rail_cost(table,[i,4+a['b'][i],8+a['c'][i],12+a['d'][i]],[0]+a['phase'])for i in range(4)]
    elif code=='TRIM':
        pieces=[sum(trim_loss(row,a['d'][i],a['p'][i],a['global'])for row in table[i::6])for i in range(6)]
    else:raise RuntimeError('unknown family')
    return sum(pieces),pieces
