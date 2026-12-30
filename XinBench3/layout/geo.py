"""KLayout geometry only. Generates candidate slots from trusted GDS, only numeric input."""
from pathlib import Path
import hashlib,json,sys,tempfile
import klayout.db as k
ROOT=Path(__file__).resolve().parent
SPEC={
 'WD':dict(cell='write_driver',layer=13,under=11,gap=70,grid=[115,35,200,90,130],window=[650,560,300,300],count=9,
           sha256='3027c91d769dbbc2de4360218c29089f54b53d83afcc1b14965bb75e3a665b9c'),
 'SA':dict(cell='sense_amp',layer=11,under=1,gap=70,grid=[115,155,170,75,95],window=[900,760,275,275],count=8,
           sha256='002cef152e44ea2c7f472310c3d194ba7803097ffd3f0ffbb9eca473c32065ef')}
def check(test,msg='geometry mismatch'):
    if not test:raise RuntimeError(msg)
def box(x,y,w,h):return k.Box(2*x,2*y,2*(x+w),2*(y+h))
def area(x):
    a=x.area();check(a%4==0,'non-integer nm2')
    return a//4
def rois(a,w,h,hidden):
    sx,sy,dx,dy=a['window']
    if hidden:
        return [[x+dx//2,y+dy//2,sx,sy]for y in range(0,h-sy,dy)for x in range(0,w-sx,dx)]
    return [[x,y,sx,sy]for y in range(0,h-sy+1,dy)for x in range(0,w-sx+1,dx)]
def region(l,layer):
    return k.Region(l.top_cell().begin_shapes_rec(l.layer(layer,0))).merged()
def load(case):
    a=SPEC[case]
    p=ROOT/'base'/(a['cell']+'.gds')
    check(hashlib.sha256(p.read_bytes()).hexdigest()==a['sha256'],'GDS hash mismatch')
    l=k.Layout();l.read(str(p));cell=l.top_cell();b=cell.bbox()
    check(l.cells()==1 and cell.name==a['cell'] and l.dbu==.0005 and b.left==b.bottom==0)
    w,h=b.width()//2,b.height()//2
    r=region(l,a['layer']);under=region(l,a['under']);ban=r.sized(a['gap']*2)
    x0,y0,s,bw,bh=a['grid']
    slots=[[x,y,bw,bh]for y in range(y0,h-bh-34,s)for x in range(x0,w-bw-34,s)if (ban&k.Region(box(x,y,bw,bh))).is_empty()]
    return a,l,w,h,r,under,slots

def matrix(case,hidden):
    a,l,w,h,r,u,slots=load(case)
    rr=rois(a,w,h,hidden);fd=[k.Region(box(*s))for s in slots]
    rows=[]
    for bounds in rr:
        target=k.Region(box(*bounds));rows.append([*bounds,area(target&r),*[area(target&f)for f in fd]])
    return dict(**a,width=w,height=h,slots=slots,projection=[area(f&u)for f in fd],rows=rows,klayout=k.__version__,original_nm2=area(r))

def labelmap(l):
    return sorted((str(l.get_info(i)),str(shape.text))for i in l.layer_indices()for shape in l.top_cell().shapes(i).each()if shape.is_text())
def same_base(orig,after,layer,added):
    check(after.dbu==orig.dbu and after.cells()==1 and after.top_cell().name==orig.top_cell().name,'cell or grid changed')
    check(orig.top_cell().bbox()==after.top_cell().bbox()and labelmap(orig)==labelmap(after),'boundary or labels changed')
    layers=lambda obj:{(obj.get_info(i).layer,obj.get_info(i).datatype)for i in obj.layer_indices()}
    check(layers(orig)==layers(after),'layers changed')
    for num,dt in layers(orig):
        r=k.Region(orig.top_cell().begin_shapes_rec(orig.layer(num,dt)))
        s=k.Region(after.top_cell().begin_shapes_rec(after.layer(num,dt)))
        if (num,dt)==(layer,0):
            check((r&added).is_empty()and ((s-r)^added).is_empty(),'wrong additions')
            r+=added
        check((s^r).is_empty(),'unexpected shape mutation')
def spacing(added,source,bounds,gap,wh):
    check((added-k.Region(bounds.enlarged(-70))).is_empty(),'fill outside margin')
    check((added&source.sized(gap*2)).is_empty(),'existing route clearance')
    for i,x in enumerate(wh):
        rr=k.Region(x.enlarged(gap*2))
        for y in wh[:i]:check((rr&k.Region(y)).is_empty(),'mutual clearance')
def run(n,ids,hidden,dump=None):
    check(type(n)==str and n in SPEC and type(hidden)==bool and type(ids)==list and len(ids)==SPEC[n]['count'])
    a,l,w,h,base,under,slots=load(n)
    check(all(type(j)==int and 1<=j<=len(slots)for j in ids)and ids==sorted(set(ids)))
    original=k.Layout();original.read(str(ROOT/'base'/(a['cell']+'.gds')))
    fill=k.Region();boxes=[];target=l.top_cell().shapes(l.layer(a['layer'],0))
    for j in ids:
        x=box(*slots[j-1]);target.insert(x);fill.insert(x);boxes.append(x)
    spacing(fill,base,original.top_cell().bbox(),a['gap'],boxes)
    with tempfile.TemporaryDirectory(prefix='.dfm-',dir=ROOT)as td:
        path=Path(td)/'top.gds';opt=k.SaveLayoutOptions();opt.gds2_write_timestamps=False
        l.write(str(path),opt)
        after=k.Layout();after.read(str(path));blob=path.read_bytes()
        if dump is not None:dump.write_bytes(blob)
    same_base(original,after,a['layer'],fill)
    post=region(after,a['layer']);measured=(post-base).merged()
    check(measured.count()==len(ids)and area(measured)==len(ids)*a['grid'][3]*a['grid'][4])
    spacing(measured,base,after.top_cell().bbox(),a['gap'],[p.bbox()for p in measured.each()])
    out=dict(geometry_ok=True,klayout=k.__version__,fill_nm2=area(measured),projection=area(measured&under),
             base_nm2=area(base),after_nm2=area(post),gds_sha256=hashlib.sha256(blob).hexdigest())
    for stage in (['public','hidden']if hidden else ['public']):
        data=json.loads((ROOT/(n+'.'+stage+'.json')).read_bytes())
        check(data['slots']==slots and data['sha256']==a['sha256'])
        check(data['projection']==[area(under&k.Region(box(*s)))for s in slots])
        windows=rois(a,w,h,stage=='hidden')
        check([r[:4]for r in data['rows']]==windows)
        values=[area(k.Region(box(*win))&post)for win in windows]
        check([row[4]+sum(row[4+i]for i in ids)for row in data['rows']]==values,'table differs from GDS roundtrip')
        out[stage]=values
    return out
if __name__=='__main__':
    if sys.argv[1:]==['--check']:
        for n in SPEC:
            for h in (False,True):
                x=matrix(n,h);name=n+('.hidden'if h else '.public')+'.json'
                check(x==json.loads((ROOT/name).read_bytes()),name)
                print(n,h,len(x['slots']),len(x['rows']),x['klayout'])
    else:
        n,i,h=json.loads(sys.stdin.read(2048))
        print(json.dumps(run(n,i,h)))
