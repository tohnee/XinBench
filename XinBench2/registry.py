"""Static run inventory. Stage locks are required even when there is no model submission."""
from engine.common import *
SEALS={
'01-sram':'829eeac8a81be893e2301aac5670fba669d2d993e4b840c91c48bcde01480ee3',
'02-sem':'43140409403baccd200f6ec89f2fc2e8071e384c38c5c077712c26fab7eb46ec',
'03-nand':'8e0935fe3db0bb48072b3c0fe30cbbdd98ee8788ddc72cc15a537799510e6a7b',
'04-nand':'9791eb9456578b4ae91dd3e3281d588e48b44c47d99cab6403a1bc61272b7e00',
'05-gaa':'9c65550ac32a4e628a5826ac22ec9b3f50bdeb3d76451079656d71e65ae65d06',
'06-nand':'4fd3828c6f75aa54907720271d621696f94a8b710bad2d59bdf02416f208ac1d',
'07-expert':'8f7bfff91028d52ffee0ab445c4120470af0d1b116f263bd41083508c63fdf68',
'08-slc':'fad55d84b668a3a9034fa875385e231e1712c66302e059749ecc820ad9783783',
}
def registry():
    ids=set();pids=set()
    require({p.parent.name for p in ROOT.glob('data/*/lock.json')}==set(SEALS))
    stages={}
    for stage,digest in SEALS.items():
        l,rows=loadstage(stage);require(l['digest']==digest)
        for r in rows:
            require(r['id'] not in ids and r['prompt'] not in pids)
            ids.add(r['id']);pids.add(r['prompt'])
        stages[stage]=(l,rows)
    require(len(ids)==26)
    return stages
def regenerate():
    from builders import sram,sem,nand as n,gaa,expert,slc
    from nand import blind
    gens=[sram.gen,sem.gen,lambda:n.gen(1,4),lambda:n.gen(5,6),gaa.gen,blind.gen,expert.gen,slc.gen]
    for (k,(_,rows)),gen in zip(registry().items(),gens,strict=True):
        require(sha(rows)==sha(gen()),k+' regeneration mismatch');print(k,len(rows),'matched')
    for stem in ('hardware','gaa','sem'):
        for name,rec in read(ROOT/'sources'/(stem+'.json')).items():
            p=ROOT/'sources'/('gaa/'+rec['name'] if stem=='gaa' else name+'.csv')
            require(sha(p.read_bytes())==rec['sha256'],name)
    roster=read(ROOT/'nand/fullSLC/manifest.json')
    require(len(roster)==11 and sum(r['bytes']for r in roster.values())==56532989)
    for name,rec in roster.items():
        b=(ROOT/'nand/fullSLC'/name).read_bytes()
        require(sha(b)==rec['sha256'] and hashlib.md5(b).hexdigest()==rec['md5'] and len(b)==rec['bytes'])
if __name__=='__main__':regenerate()
