import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from lab.score import *
class EvidenceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.sets=labs()
    def test_isolation(self):
        imgs=set()
        for s,(l,qs)in self.sets.items():
            for r in project(qs):
                self.assertEqual(set(r),{'id','prompt','images'})
                for i in r['images']:
                    self.assertTrue(i['sha256'] not in imgs);imgs.add(i['sha256'])
        self.assertEqual(len(imgs),10)
    def test_controls(self):
        for k in self.sets['sem'][1]:
            for j,d in enumerate(k['tolerances']):
                x=k['answer'].copy();x[j]+=d
                self.assertTrue(grade(k,pack(x))['passed'])
                x[j]+=1;self.assertFalse(grade(k,pack(x))['passed'])
            for x in ([],[True]*len(k['answer']),[float(i)for i in k['answer']]):
                self.assertFalse(grade(k,pack(x))['passed'])
    def test_offline(self):
        xs=[pack(dict(id=k['id'],answer=pack(k['answer']).decode()))for _,qs in self.sets.values()for k in qs]
        self.assertEqual(external(xs)['summary']['passed'],10)
        self.assertRaises(ValueError,external,xs+xs[:1])
        self.assertEqual(external([])['summary']['unknown'],10)
    def test_unchanged(self):
        for stage,(l,qs)in self.sets.items():
            for k in qs:
                p=LAB/'results'/stage/k['id'];t=read(p/'ticket.json');d=read(p/'receipt.json')
                validate(t,d,k,l)
                self.assertRaises(ValueError,validate,dict(t,images=['0']),d,k,l)
if __name__=='__main__':unittest.main()
