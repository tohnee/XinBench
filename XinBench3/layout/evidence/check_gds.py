"""Run inside the KLayout interpreter. Independent axis-aligned rectangle-union area check."""
from pathlib import Path
import sys,json,hashlib,collections
import klayout.db as k
OUT=Path(__file__).resolve().parent;ROOT=OUT.parent
sys.path.insert(0,str(ROOT))
import geo,suite

def check(t,msg='independent geometry control failed'):
    if not t:raise RuntimeError(msg)
def rect(r):
    return (r.left//2,r.bottom//2,r.right//2,r.top//2)
def tuples(layout,layer):
    ans=[]
    for shape in layout.top_cell().shapes(layout.layer(layer,0)).each():
        if shape.is_text():continue
        check(shape.is_box());b=shape.box
        check(all(v%2==0 for v in [b.left,b.right,b.bottom,b.top]))
        ans.append(rect(b))
    return ans
def bounds(s):
    x,y,w,h=s;return x,y,x+w,y+h
def union(rs,clip):
    # Rectangle sweep, independent of Region, all coordinates in integer nm.
    l,b,r,t=clip
    spans=[(max(l,x),max(b,y),min(r,u),min(t,v))for x,y,u,v in rs if x<r and u>l and y<t and v>b]
    xs=sorted({x for row in spans for x in row[::2]})
    a=0
    for left,right in zip(xs,xs[1:]):
        hi=b
        for y,v in sorted((y,v)for x,y,u,v in spans if x<=left and u>=right):
            a+=(right-left)*max(v-max(y,hi),0);hi=max(v,hi)
    return a
def read(path):
    obj=k.Layout();obj.read(str(path));return obj
def reject(func,*args):
    try:func(*args)
    except RuntimeError:return
    raise RuntimeError('geometry mutation accepted')
def main():
    for n in ('WD','SA'):
        a,l,w,h,base,under,slots=geo.load(n)
        orig=tuples(l,a['layer']);reference=tuples(l,a['under']);rects=list(map(bounds,slots))
        check(union(orig,(0,0,w,h))==geo.area(base))
        for i,(x,y,u,v) in enumerate(rects):
            check(min(x,y,w-u,h-v)>=35)
            for lft,bot,rt,top in rects[:i]+orig:
                check(max(x-rt,lft-u,y-top,bot-v)>=70)
        for hidden in (False,True):
            data=json.loads((ROOT/(n+('.hidden' if hidden else '.public')+'.json')).read_bytes())
            check(data==geo.matrix(n,hidden))
            for x,y,sw,sh,initial,*pairs in data['rows']:
                roi=(x,y,x+sw,y+sh)
                check(union(orig,roi)==initial)
                check([union([r],roi) for r in rects]==pairs)
            check([union(reference,r)for r in rects]==data['projection'])
        # Deliberately violate spacing, edge clearance and unchanged-layer invariants.
        bb=l.top_cell().bbox()
        o=k.Box(0,0,160,160)
        reject(geo.spacing,k.Region(o),base,bb,140,[o])
        o=geo.box(*slots[0]);reject(geo.spacing,k.Region(o),base,bb,140,[o,o])
        reject(geo.spacing,k.Region(o),base+k.Region(o),bb,140,[o])
        broken=read(ROOT/'base'/(a['cell']+'.gds'));broken.top_cell().shapes(broken.layer(a['under'],0)).clear()
        reject(geo.same_base,l,broken,a['layer'],k.Region())
        for fn in (suite.gold,suite.bad,suite.visible_only):
            chosen=fn(suite.PREFIX+n)['slots'];dest=OUT/(n+'-'+fn.__name__+'.gds')
            results=geo.run(n,chosen,True,dump=dest if '--write'in sys.argv else None)
            check(results['gds_sha256']==hashlib.sha256(dest.read_bytes()).hexdigest())
            after=read(dest)
            all_rects=tuples(after,a['layer'])
            check(collections.Counter(all_rects)==collections.Counter(orig+[rects[i-1]for i in chosen]))
            check(union(all_rects,(0,0,w,h))==results['after_nm2'])
            for test in ('public','hidden'):
                d=json.loads((ROOT/(n+'.'+test+'.json')).read_bytes())
                check(results[test]==[union(all_rects,bounds(row[:4]))for row in d['rows']])
        print(n,'all slot contributions, spacings, projections, 3 GDS replays and 4 deliberate geometry faults checked')
if __name__=='__main__':main()
