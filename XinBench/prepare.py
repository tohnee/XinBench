"""Build a sealed exam batch. No model calls."""
from engine.common import *
from engine.grade import controls
import sys
def batch(stage):
    if stage=='06-extra':return read(ROOT/'challenge/items.json')
    if stage=='05-ion':return read(ROOT/'phm/ion_items.json')
    if stage.startswith('00-'):
        raw=[parse(line) for line in (ROOT/'original/dispatch.jsonl').read_bytes().splitlines()]
        require(len(raw)==len({k['id'] for k in raw})==19)
        rows=[]
        for r in raw:
            group='qa' if r['id'].endswith(('0017','0021')) else 'sil' if r['id'].startswith('case_') else 'rtl' if r['id']=='cvdp_copilot_sdram_controller_0001' else 'commercial' if r['id'].startswith('cvdp') else 'layout'
            if '00-'+group!=stage or (group not in ('commercial','sil','layout') and not r['ready']):continue
            require(r['prompt_sha256']==sha(r['prompt'].encode()))
            if group=='layout':
                q=parse(r['prompt'])
                q['delivery']='This is the offline, single-turn XinBench transport for the GDSII artifact. The original layout engineering objective, constraints, circuit and testbench below are authoritative. There is no interactive MCP, filesystem, command or submission endpoint. Use the supplied official rule decks. Return ONLY one strict JSON object representing the complete final flat GDSII layout, with exactly two fields: {"rects":[[layer,x1,y1,x2,y2],...],"labels":[[layer,x,y,"pin"],...]}. All coordinates in integer nm, x1<x2, y1<y2. Layer numbers are integers 1..29. Text on poly or metal only. Datatype and texttype 0. Rectangles on the same layer can overlap. The transport writes each rectangle as a GDSII BOUNDARY and each label as TEXT with no other edits. The top cell name is '+r['id'].split('.')[-1]+'. No Markdown, explanation, placeholders, additional properties, program or code.'
                q['resources']={f.name:f.read_text() for f in sorted((ROOT/'layout/resource').glob('*.ly*'))}
                r['prompt']=json.dumps(q,ensure_ascii=False,sort_keys=True)
            rows.append(dict(id=r['id'],tier='P0',family=group,source=r['suite'],kind='原题' if group!='layout' else '原题转交',format='upstream',grader=r['grader'],provenance=r['url'],prompt=r['prompt']))
        return rows
    file,tier={'01-core':('core','P0'),'02-fab':('fab','P0'),'03-device':('device','P0'),'04-device':('device','P1'),'05-fab':('fab','P1'),'04-loop':('loop','P1'),'05-phm':('phm','P1')}[stage]
    if file=='loop':return read(ROOT/'device/extra.json')
    return [k for k in read(ROOT/file/'items.json') if k['tier']==tier]
if __name__=='__main__':
    for stage in sys.argv[1:]:
        rows=batch(stage)
        neg=sum(controls(r) for r in rows if r.get('format')!='upstream')
        freeze(rows,stage)
        print(stage,len(rows),neg,loadstage(stage)[0]['digest'])
