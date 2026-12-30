from unittest import TestCase,main
from copy import deepcopy
import tempfile
from engine.common import *
from engine.grade import evaluate
from engine.dispatch import interpret
from recount import *
from exam import score,questions
from enterprise.offline import compile_set,grade
class Exam(TestCase):
    def test_frozen(self):
        a=list(all_cases())
        self.assertEqual(len(a),72)
        for track,n in [('original',19),('engineering',47),('challenge',6)]:
            rows=[r for r in a if split_track(r[0])==track]
            self.assertEqual(len(rows),n)
            self.assertEqual([parse(b) for b in (ROOT/'public'/(track+'.jsonl')).read_bytes().splitlines()],questions(rows))
            if track!='original':
                y={r['id']:pack(r['answer']).decode() for s,l,r in rows}
                self.assertEqual(score(rows,y)['summary']['passed'],n)
                self.assertEqual(score(rows,{})['summary']['failed'],n)
                with self.assertRaises(ValueError):score(rows,dict(y,wrong='[1]'))
    def test_grammar(self):
        k={'answer':[1,0.5,'PASS']}
        for s in ['["1",0.5,"PASS"]','[true,0.5,"PASS"]','[1,0.5,"Pass"]','[1,0.5,"PASS",0]','[1,0.5,"PASS"]x','1','null','[1,0.5,{"a":0,"a":1}]','[NaN,0.5,"PASS"]','[1,1e1234567,"PASS"]','[1,0.500000000000000000001,"PASS"]']:
            self.assertFalse(evaluate(k,s)[0])
        self.assertTrue(evaluate(k,' [1.0,5e-1,"PASS"]\n')[0])
    def test_tamper(self):
        lock,rows=loadstage('00-qa');k=rows[0];p=ROOT/'results/00-qa'/k['id']
        t=read(p/'ticket.json');r=read(p/'receipt.json')
        for key,val in [('model','different'),('effort','high'),('tools',1),('start','2001-01-01T00:00:00+00:00'),('binding','dead'),('prompt_sha256','dead')]:
            with self.assertRaises(ValueError):ticket_read(k,lock,dict(t,**{key:val}))
        with self.assertRaises(ValueError):receipt_read(t,dict(r,answer='alternate'))
        for key,val in [('answer','x'),('tool_events',1),('exit',1),('id','wrong'),('ticket','wrong'),('echo_model',['other']),('echo_effort',['xhigh']),('events',['turn.completed'])]:
            temp=dict(r,**{key:val});temp.pop('receipt_sha256');temp['receipt_sha256']=sha(temp)
            with self.assertRaises(ValueError):receipt_read(t,temp)
    def test_interpret(self):
        M={'type':'item.completed','item':{'type':'agent_message','text':'[1]'}}
        T={'type':'item.completed','item':{'type':'tool_call'}}
        def simulate(items,total=1,timeout=False):
            return interpret(b'\n'.join(pack(x) for x in [{'type':'turn.started'},*items,{'type':'turn.completed','usage':dict(input_tokens=1,output_tokens=total)}]),b'',0,timeout)['status']
        self.assertEqual(simulate([M]),'complete')
        self.assertEqual(simulate([M,T]),'protocol_error')
        self.assertEqual(simulate([M,M]),'protocol_error')
        self.assertEqual(simulate([M],70000),'over_budget')
        self.assertEqual(simulate([],timeout=True),'deadline')
    def test_unknown(self):
        info,rows=compute()
        self.assertEqual(info['validation'],{'positive':53,'negative':1698})
        self.assertEqual(info['groups']['engineering']['total']['unknown'],1)
        self.assertIsNone(info['groups']['engineering']['total']['pass_at_1'])
    def test_local_only(self):
        f=read(ROOT/'enterprise/fixture.json');d=compile_set(f)
        self.assertEqual(len(d['test']),3);self.assertEqual(d['census']['ft_censored'],1)
        self.assertEqual(grade(d,d['keys'])['metrics']['FT_exact'],2)
        self.assertEqual(grade(d,{})['metrics']['FA_invalid'],1)
        self.assertNotIn('CONTACT',str(d['test']))
        self.assertNotIn('REPROBE',str(d['test']))
        for table,row in [('cp',['A','D6',164,1,77]),('cp',f['cp'][0]),('ft',f['ft'][0]),('ft',['E','D5',190,1]),('work',['W4','G','D9',220,'TEST']),('fa',['W3',175,'CAUSE','HOLD',True])]:
            obj=deepcopy(f);obj[table].append(row)
            with self.assertRaises(ValueError):compile_set(obj)
        with self.assertRaises(ValueError):compile_set(dict(f,authorized=False))
if __name__=='__main__':main()
