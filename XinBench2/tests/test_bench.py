import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from engine.common import *
from engine.grade import assess
from engine.dispatch import interpret
from exam import cases,export,score
from recount import receipt
from unittest.mock import patch
class Test(unittest.TestCase):
    @classmethod
    def setUpClass(c):c.q=cases()
    def test_export(self):
        raw=[parse(l)for l in export().splitlines()]
        self.assertEqual(len(raw),26)
        self.assertTrue(all(set(r)=={'id','prompt'}for r in raw))
    def test_duplicate(self):
        x=pack(dict(id=next(iter(self.q)),answer='[0]'))
        for xs in ([x,x],[b'{"id":"x","id":"y"}'],[b'{"id":"case_2001","answer":"[]"}']):
            self.assertRaises(ValueError,score,xs)
    def test_positive(self):
        z=score([pack(dict(id=i,answer=pack(r['answer']).decode())) for i,r in self.q.items()])
        self.assertEqual(z['summary']['optimal_or_exact_at_1'],1.)
    def test_missing(self):
        z=score([])['summary'];self.assertIsNone(z['pass_at_1']);self.assertEqual(z['unknown'],26)
    def test_formats(self):
        for r in self.q.values():
            for txt in ('[true]','[Infinity]','[NaN]','null','[]','{}','[1.5]','<ok>','[1] [1]','[1e50000]','[1,'*2000):
                self.assertFalse(assess(r,txt)['passed'])
    def test_exclusion(self):
        with self.assertRaises(ValueError):fresh([dict(id='case_25018',prompt='x')])
        with zipfile.ZipFile(ROOT/'archive/XinBench-1.0.zip') as z:
            q=parse(z.read('XinBench/data/00-sil/questions.json'))[0]
        with self.assertRaises(ValueError):fresh([dict(id='XB2-NOVEL',prompt=q['prompt'])])
    def test_rank(self):
        for r in self.q.values():
            if r['kind']=='exact':continue
            u=r['utilities'];v=sorted(u.values());a=v[math.ceil(.90*len(u))-1]
            for k in [min(u,key=u.get),max(u,key=u.get),next(k for k in u if u[k]==a)]:
                result=assess(r,'['+k+']');self.assertEqual(result['passed'],u[k]>=a)
                self.assertEqual(result['regret'],v[-1]-u[k])
            self.assertFalse(assess(r,pack([float(i)for i in r['answer']]))['passed'])
    def test_receipt_tamper(self):
        l,rs=loadstage('01-sram');r=rs[0];p=ROOT/'results/01-sram'/r['id']
        t=read(p/'ticket.json');d=read(p/'receipt.json');receipt(r,l,t,d)
        for k,v in [('effort','low'),('model','other'),('tools',1),('prompt_sha256','invalid')]:
            self.assertRaises(ValueError,receipt,r,l,dict(t,**{k:v}),d)
        self.assertRaises(ValueError,receipt,r,l,t,dict(d,answer='[]'))
    def test_client_warning(self):
        ev=[{'type':'thread.started'},{'type':'item.completed','item':{'type':'error'}},{'type':'turn.started'},{'type':'item.completed','item':{'type':'agent_message','text':'[1]'}},{'type':'turn.completed','usage':{'input_tokens':1,'output_tokens':1}}]
        run=lambda:interpret(b'\n'.join(pack(r) for r in ev),b'',0,False)
        self.assertEqual(run()['status'],'complete')
        ev.insert(3,dict(type='item.completed',item={'type':'command_execution'}))
        self.assertEqual(run()['status'],'protocol_error')
    def test_no_resubmit(self):
        from engine.dispatch import run
        with patch('engine.dispatch.quota',side_effect=AssertionError)as q:
            run('01-sram');q.assert_not_called()
import zipfile
if __name__=='__main__':unittest.main()
