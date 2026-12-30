"""Preserve service diagnostics for new calls. Same exam, command and verdict policy.
Retry account/model metadata ONLY before creating a ticket. No repeated generation."""
from engine import dispatch as d
from engine.common import *
import sys,time
original=d.interpret
def annotated(raw,err,ret,expired):
    out=original(raw,err,ret,expired)
    if out['status']=='protocol_error':
        # A client warning can appear before the actual turn. Save the public response
        # and counters only for diagnosis, never change a rejected protocol verdict.
        rows=[parse(l) for l in raw.splitlines() if l.strip()]
        out['diagnostic_messages']=[i['item'].get('text','') for i in rows if i['type']=='item.completed' and i['item']['type']=='agent_message']
        out['diagnostic_usage']=[i.get('usage') for i in rows if i['type']=='turn.completed']
    return out
provider=d.quota
def check():
    for j in range(5):
        try:
            q=provider()
            if q.get('model')==MODEL and 'max' in q.get('efforts',[]) and q['ordinary'] is not None:return q
        except (OSError,TimeoutError):pass
        print('metadata unavailable',j+1,flush=True)
        time.sleep(12*(j+1))
    raise RuntimeError('cannot verify account')
if __name__=='__main__':
    d.interpret=annotated;d.quota=check
    d.run(sys.argv[1],sys.argv[2:] or None,workers=2)
