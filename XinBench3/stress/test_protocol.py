"""Protocol regression tests use local fixtures only. No real model and no EDA calls."""
import unittest,tempfile
from unittest.mock import patch
from pathlib import Path
from analysis import paired,exact,describe,collect
import experiment,runner
from bench import raw_answer,pack,check,sha,now,digest,read,put

class Fixture:
    def __init__(self,*a,probes=0):
        self.thread='synthetic'
        self.out=[]
        self.packets=[{'id':4,'result':{'turn':{'id':'turn'}}},{'method':'turn/started','params':{'threadId':self.thread,'turn':{'id':'turn'}}}]
        for j in range(probes):
            self.packets.extend([{'id':100+j,'method':'item/tool/call','params':{'threadId':self.thread,'tool':'test_candidate','callId':str(j),'turnId':'turn','arguments':{'candidate_json':'{"a":1}'}}},
             {'method':'item/completed','params':{'item':{'type':'dynamicToolCall'}}}])
        self.packets.extend([{'method':'thread/tokenUsage/updated','params':{'tokenUsage':{'total':{'totalTokens':100,'outputTokens':12}}}},
            {'method':'item/completed','params':{'item':{'type':'agentMessage','text':'{"answer":1}'}}},
            {'method':'turn/completed','params':{'threadId':self.thread,'turn':{'id':'turn','status':'completed'}}}])
    def __enter__(self):return self
    def __exit__(self,*a):pass
    def setup(self,m):
        return dict(model=runner.MODEL,effort='max',provider='openai',approval='never',sandbox='readOnly',ephemeral=True,mcp_tools=0,instruction_sources=1)
    def send(self,d):self.out.append(d)
    def receive(self):return self.packets.pop(0)

class Protocol(unittest.TestCase):
    def test_strict_json(self):
        for x in ('',None,[],'[3]','{"x":NaN}','{"x":1e399}','{"x":1,"x":1}','{"x":{"y":0,"y":2}}','{}{}','{}\nexplain','{"a":1}'+' '*16384):
            with self.subTest(x=str(x)[:18]),self.assertRaises(ValueError):raw_answer(x)
        self.assertEqual(raw_answer(' {"x":[3]} \n'),{'x':[3]})
    def test_exact(self):
        self.assertEqual(exact(6,0),.03125);self.assertEqual(exact(0,6),.03125)
        self.assertEqual(exact(0,0),1);self.assertEqual(exact(1,1),1)
        self.assertEqual(paired([(True,False),(False,True),(False,True),(True,True)])['delta_pp'],25)
    def test_missing(self):
        self.assertIsNone(paired([(False,None),(True,True)])['delta_pp'])
        z={'passed':None,'elapsed':None,'usage':{},'probes':[]}
        self.assertIsNone(describe([z])['pass_at_1'])
        self.assertEqual(describe([z])['unknown'],1)
    def dry(self,n,m):
        r={};s=Fixture(probes=n)
        runner.play(s,m,'fixture',lambda x:dict(passed=False),r,lambda x:None)
        self.assertEqual(len([d for d in s.out if d.get('method')=='turn/start']),1)
        return r
    def test_no_tools(self):
        self.assertEqual(self.dry(1,'closed')['status'],'protocol_error')
        self.assertEqual(self.dry(0,'closed')['status'],'complete')
    def test_agent(self):
        self.assertEqual(self.dry(0,'agent')['status'],'complete')
        self.assertEqual(self.dry(6,'agent')['status'],'complete')
        self.assertEqual(len(self.dry(7,'agent')['probes']),6)
        self.assertEqual(self.dry(10,'agent')['status'],'excess_calls')
    def test_mcp(self):
        setup=Fixture().setup('agent')
        with self.assertRaises(ValueError):runner.safe_setup({**setup,'mcp_tools':1})
        with self.assertRaises(ValueError):runner.safe_setup({**setup,'effort':'high'})
    def test_reservation(self):
        with tempfile.TemporaryDirectory()as d:
            f=Path(d)/'freeze.json';put(f,{'fixture':1})
            with patch.object(experiment,'ROOT',Path(d)),patch.object(experiment,'F',f),patch.object(experiment,'Server',Fixture):
                q={'fixture':dict(prompt='fixture',prompt_sha256=sha(b'fixture'))}
                c={'cli':'fixture','ordinary':True,'freeze_sha256':digest(f)}
                def job():return experiment.use(q,'fixture','closed',c)
                self.assertEqual(job(),'complete');self.assertEqual(job(),'preserved')
                dest=experiment.directory('fixture','closed')
                (dest/'receipt.json').unlink()
                self.assertEqual(job(),'preserved')
                with self.assertRaises(FileExistsError):put(dest/'ticket.json',{},True)
                with self.assertRaises(ValueError):experiment.check_ticket(read(dest/'ticket.json'),'fixture','agent',q)
if __name__=='__main__':unittest.main()
