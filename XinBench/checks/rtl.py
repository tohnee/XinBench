"""Offline diagnostic. Replay the submitted bytes, then a separately named non-scoring control."""
import sys,hashlib,json,re,os
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'original'))
from bridge import card,sha,RTL
from control import setup,native
setup()
r=json.loads((here.parent/'results/00-rtl'/RTL/'receipt.json').read_text())
model=r['answer']
assert sha(model.encode())==r['answer_sha256']
assert r['status']=='complete'
# Diagnostic only, NOT a model verdict. Leave first submission intact.
positive=model.replace('assign sdram_cke = (state != INIT);','assign sdram_cke = !reset;').replace('assign dq_out = (state == WRITE) ? write_data : 16\'d0;', 'assign dq_out = write_data;').replace('cycle_count == 10\'d1023','cycle_count == 10\'d1023').replace('REFRESH: begin\n                    state <= IDLE;',"""REFRESH: begin
                    if (cycle_count == 1) begin
                        cycle_count <= 0;
                        state <= IDLE;
                    end else cycle_count <= cycle_count + 1;""")
assert model!=positive
capture=[]
old=native.run
def collect(*args,**kwargs):
    out=old(*args,**kwargs)
    for line in out[1].splitlines():
        if any(m in line for m in ['[ERROR]', 'AssertionError','Error:','assert dut.','passed,','PASSED','FAILED','sdram_cke value','value is :']):
            capture.append(re.sub(r'/[^ ]+/','<dir>/',line.strip())[-210:])
    return out
native.run=collect
for label,body in [('unmodified_replay',model),('additional_control',positive)]:
    capture.clear()
    result=native.evaluate(card(RTL),{'rtl/sdram_controller.sv':body})
    result.pop('detail',None)
    d=dict(diagnostic=label,counts_in_model_score=False,sha256=sha(body.encode()),result=result,lines=capture[:12])
    print(label,result,capture[:3],flush=True)
    (here/(label+'.json')).write_text(json.dumps(d,indent=2)+'\n')
