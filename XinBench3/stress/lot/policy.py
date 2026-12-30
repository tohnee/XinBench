"""Pure electric test policy accounting."""
from functools import lru_cache
def edge(t,i,r,j,s):
    d,p=t[i][1-r];x,y=t[j][s]
    return abs(d-x)+6*abs(p-y)+4*max(0,x-d-250)+20*max(0,y-p-12)
def segment(t,i,j,d,p):
    value=0
    for x in range(i+1,j):
        a,b=[t[x][k]-(t[i][k]*(j-x)+t[j][k]*(x-i))//(j-i)-2*v for k,v in enumerate((d,p))]
        value+=abs(a)+abs(b)+3*max(a,0)+4*max(b,0)+30*(max(a,b)>=5)
    return value
def loss(c,a,t):
    if c=='BEAT':
        o=a['order']+[0];r=a['rev']+[0]
        v=[edge(t,o[i],r[i],o[i+1],r[i+1])for i in range(12)]
    else:
        v=[segment(t,i,j,d,p)for i,j,d,p in zip(a['knots'],a['knots'][1:],a['d'],a['p'])]
    return sum(v),v
def issue(c,a):
    fields={'order':(12,11),'rev':(12,1)} if c=='BEAT'else {'knots':(8,31),'d':(7,3),'p':(7,3)}
    if type(a)!=dict or set(a)!=set(fields):return '字段须为 '+','.join(fields)
    for key,(n,m) in fields.items():
        if type(a[key])!=list or len(a[key])!=n or any(type(x)!=int or x<0 or x>m for x in a[key]):
            return f'{key} 必须是 {n} 个 0..{m} 整数'
    if c=='BEAT':
        r=a['rev']
        if a['order'][0]!=0 or len(set(a['order']))<12:return 'order 必须是以 0 开始的排列'
        if r[0]!=0 or sum(r)!=5 or any(x==y==1 for x,y in zip(r,r[1:])):return '反向档须恰五个、不相邻、首项为 0'
    else:
        k=a['knots']
        if k[0]!=0 or k[-1]!=31 or not all(2<=y-x<=7 for x,y in zip(k,k[1:])):return '节点首尾或跨度不符'
        if sum(a['d']+a['p'])>15:return '偏置总预算超出'
        if any(x+y>4 for x,y in zip(a['d'],a['p'])):return '单段偏置超出'
