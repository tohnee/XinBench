"""Fixed-design, finite-input transient fixtures, FreePDK45 VTG, ngspice batch."""
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil,subprocess,hashlib,os,re,json,math
HERE=Path(__file__).resolve().parent
INDEX=json.loads((HERE/'models/index.json').read_bytes())
# (tag, nMOS card, pMOS card, supply mV, temperature C, external load percent, parasitic stress percent)
DEV=(('H1','ss','ff',940,75,105,110),('H2','ff','ss',960,50,110,105),('H3','ss','ss',920,95,113,113))
PUBLIC=(('P1','nom','nom',1000,27,100,100),('P2','ss','ss',930,85,110,110),('P3','ff','ff',1050,0,95,95))
PRIVATE=(('H1','ss','ff',945,78,108,112),('H2','ff','ss',960,47,109,106),('H3','ss','ss',922,93,113,112))
BOUNDS={
 '6T':{'down':(4,13,1),'up':(2,7,1),'pass':(3,10,1),'wl':(850,1050,25)},
 '8T':{'gate':(4,15,1),'foot':(4,15,1),'keep':(2,8,1),'bias':(0,400,25)},
 'BL':{'n1':(3,14,1),'p1':(4,20,1),'n2':(9,32,1),'p2':(12,40,1)},
 '1T1C':{'access':(3,15,1),'cell':(10,32,1),'read':(75,400,25),'write':(250,550,25)}}
def card(corner,kind):
    name='models/'+corner+'_'+kind+'MOS_VTG.inc'
    raw=(HERE/name).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=INDEX[name]['sha256']:raise RuntimeError('model hash mismatch')
    return raw.decode('ascii')

class Deck:
    def __init__(self,c):
        tag,n,p,mv,t,cap,stress=c
        self.k=cap/100;self.z=stress/100;self.v=mv/1000
        self.l=['XB3 memory test fixture '+tag,card(n,'N'),card(p,'P'),
                '.options method=gear maxord=2 reltol=0.0001 abstol=1e-13 vntol=1e-7',
                f'.temp {t}',f'Vrail vdd 0 {self.v}']
        self.names=[]
    def put(self,*r):self.l.extend(r)
    def sample(self,node,t):
        name='obs'+str(len(self.names));self.names.append(name)
        spec=f'find v({node}) at={t}p' if type(t)==int else t
        self.put(f'.measure tran {name} '+spec)
    def fet(self,d,g,s,f,w):
        bulk='vdd' if f=='P' else '0'
        self.put(f'M{len(self.l)} {d} {g} {s} {bulk} {f}MOS_VTG l=50n w={w*40}n')
    def inv(self,x,y,n,p):
        self.fet(y,x,'0','N',n);self.fet(y,x,'vdd','P',p)
    def cell(self,q,b,p,d,init):
        self.inv(b,q,d,p);self.inv(q,b,d,p)
        self.put(f'C{q} {q} 0 {1.5*self.z}f',f'C{b} {b} 0 {1.5*self.z}f',f'.ic v({q})={self.v*init} v({b})={self.v*(1-init)}')
    def pulse(self,node,h,t=140):
        self.put(f'V{node} {node} 0 pulse(0 {h} 20p 10p 10p {t}p 2n)')
    def finish(self,stop):return '\n'.join([*self.l,f'.tran 1p {stop}p 0 2p uic','.end',''])

def six(d,a):
    n,p,w= a['down'],a['up'],a['pass']
    v=d.v;d.pulse('wl',v*a['wl']/1000)
    for x in ('r','w'):
        d.cell(x+'q',x+'b',p,n,0)
        d.fet(x+'q','wl',x+'left','N',w);d.fet(x+'b','wl',x+'h','N',w)
    d.put(f'Crl rleft 0 {26*d.k}f',f'Crh rh 0 {26*d.k}f',f'.ic v(rleft)={v} v(rh)={v}',
          f'Rwl wleft vdd {320*d.z}', f'Rwb wh 0 {320*d.z}')
    d.sample('rleft',125);d.sample('rh',125);d.sample('rq','max v(rq) from=20p to=185p')
    d.sample('wq',90);d.sample('wb',90);d.sample('wq',245);d.sample('wb',245)
    return d.finish(250),lambda l,h,r,q,b,Q,B:dict(swing=(h-l)*1000,disturb=r/v*1000,
              write=min(q,v-b)/v*1000,hold=min(Q,v-B)/v*1000,cost=n+p+w)

def eight(d,a):
    v=d.v;d.pulse('rwl',v,180);d.put(f'Vbias bias 0 {v*a["bias"]/1000}')
    for x,on in (('u',1),('h',0)):
        d.cell(x+'q',x+'b',3,6,on)
        d.fet(x+'q','0','vdd','N',4);d.fet(x+'b','0','vdd','N',4)
        d.fet(x,'rwl',x+'m','N',a['gate']);d.fet(x+'m',x+'q','0','N',a['foot'])
        d.fet(x,'bias','vdd','P',a['keep'])
        d.put(f'C{x} {x} 0 {23*d.k}f',f'.ic v({x})={v} v({x}m)=0',
              f'I{x} {x} 0 pulse(0 {32*d.z}u 20p 10p 10p 180p 2n)')
    d.sample('u',165);d.sample('h',185)
    d.sample('hq','max v(hq) from=20p to=200p')
    d.sample('u','integ i(Vrail) from=30p to=200p')
    return d.finish(210),lambda low,high,noise,q:dict(low=low/v*1000,high=high/v*1000,
         kick=noise/v*1000,energy=-q*v*1e15,cost=a['gate']+a['foot']+a['keep'])

def drive(d,a):
    v=d.v;d.pulse('cmd',v,320)
    d.put(f'Ri cmd inp {2600*d.z}',f'Rline out far {440*d.z}',f'Cout out 0 {9*d.k}f',
          f'Cline far 0 {32*d.k}f',f'.ic v(inp)=0 v(mid)={v} v(out)=0 v(far)=0')
    d.inv('inp','mid',a['n1'],a['p1']);d.inv('mid','out',a['n2'],a['p2'])
    for t in (130,200,460,530):d.sample('far',t)
    d.sample('out','integ i(Vrail) from=10p to=650p')
    return d.finish(660),lambda h,h2,l,l2,q:dict(rise=h/v*1000,fall=(v-l)/v*1000,settle=min(h2,v-l2)/v*1000,
            energy=-q*v*1e15,cost=sum(a.values()))

def dram(d,a):
    v=d.v;d.pulse('rw',v+a['read']/1000,155);d.pulse('ww',v+a['write']/1000,190)
    k=a['cell'];decay=.11*d.z
    for x,start in (('lo',decay),('hi',1-decay)):
        d.fet(x,'rw',x+'b','N',a['access'])
        d.put(f'C{x} {x} 0 {k}f',f'C{x}b {x}b 0 {95*d.k}f',f'.ic v({x})={v*start} v({x}b)={v/2}')
        d.sample(x+'b',145)
    d.fet('cap','ww','line','N',a['access'])
    d.put(f'Ccap cap 0 {k}f',f'Rline line vdd {350*d.z}',f'.ic v(cap)=0 v(line)={v}')
    d.sample('cap',260)
    return d.finish(265),lambda lo,hi,cap:dict(zero=(v*.5-lo)*1000,one=(hi-v*.5)*1000,restore=cap/v*1000,
        cost=5*k+10*a['access']+(a['write']+a['read'])/5)

CIRCUITS={'6T':six,'8T':eight,'BL':drive,'1T1C':dram}
def make(name,a,c):
    if type(name)!=str or name not in BOUNDS or type(a)!=dict or set(a)!=set(BOUNDS[name]):
        raise ValueError('invalid design')
    if type(c)!=tuple or c not in PUBLIC+PRIVATE+DEV:
        raise ValueError('unregistered corner')
    for k,(lo,hi,step)in BOUNDS[name].items():
        x=a[k]
        if type(x)!=int or not lo<=x<=hi or (x-lo)%step:raise ValueError('invalid dimension')
    d=Deck(c);net,metrics=CIRCUITS[name](d,a);return net,d.names,metrics
def simulate(name,a,c,trace=None):
    net,names,metrics=make(name,a,c)
    exe=shutil.which('ngspice')or'/opt/homebrew/bin/ngspice'
    try:
        with TemporaryDirectory(prefix='.ng-',dir=HERE)as path:
            (Path(path)/'fixed.cir').write_text(net)
            p=subprocess.run([exe,'-n','-b','fixed.cir'],cwd=path,capture_output=True,text=True,timeout=12,
                 env={'PATH':'/usr/bin:/bin:/opt/homebrew/bin','HOME':path,'LC_ALL':'C','OMP_NUM_THREADS':'1'})
    except (OSError,subprocess.SubprocessError)as exc:raise RuntimeError('ngspice unavailable or timed out')from exc
    out=p.stdout+'\n'+p.stderr
    if trace is not None:trace.update(net=net,log=out)
    pairs=re.findall(r'^(obs\d+)\s*=\s*([-+0-9.eE]+)',out,re.M)
    if p.returncode!=0 or [x for x,_ in pairs]!=names or re.search('(?i)aborted|fatal|failed!|timestep too small',out):
        raise RuntimeError('incomplete ngspice result: '+out[-820:])
    x=metrics(*(float(y) for _,y in pairs))
    if not all(math.isfinite(v)for v in x.values()):raise RuntimeError('nonfinite ngspice result')
    return {k:round(val,3)for k,val in x.items()}
