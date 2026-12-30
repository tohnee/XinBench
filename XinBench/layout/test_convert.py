"""Local conversion controls. Does not submit or request a model answer."""
import json,sys,unittest,subprocess,tempfile
from pathlib import Path
from convert import parse,HERE,CASE_HASH,digest,binary

class Controls(unittest.TestCase):
    def run_candidate(self,name,answer):
        with tempfile.TemporaryDirectory(dir=HERE) as tmp:
            p=Path(tmp)
            (p/'answer.txt').write_text(answer)
            subprocess.run([sys.executable,'-B',str(HERE/'convert.py'),'freepdk45.OpenRAM.'+name,str(p/'answer.txt'),str(p/'out')],check=True,timeout=290)
            v=json.loads((p/'out/validation.json').read_text())
            self.assertEqual(v['converted'],(p/'out/layout.gds').exists())
            if v['converted']:self.assertEqual(digest((p/'out/layout.gds').read_bytes()),v['gds_sha256'])
            return v
    def test_reject(self):
        for text in ['{}','{"rects":[],"rects":[],"labels":[]}','{"rects":[],"labels":[],"code":"no"}',
                     'print("NO")','```json\n{"rects":[],"labels":[]}\n```','{"rects":[],"labels":[[10,1,1,"x"]]}',
                     '{"rects":[[11,0,0,2,2.0]],"labels":[]}','{"rects":[[1,true,0,1,2]],"labels":[]}',
                     '{"rects":[[1,-1,0,0,0]],"labels":[]}','{"rects":[[30,0,0,2,2]],"labels":[]}',
                     '{"rects":[[1,0,0,NaN,2]],"labels":[]}', '{"rects":[],"labels":[[9,0,0,"a\\nb"]]}']:
            with self.assertRaises(ValueError):parse(text.encode())
    def test_all_cases(self):
        for name in CASE_HASH:
            d=self.run_candidate(name,'{"rects":[[11,-10,0,25,30],[11,-10,0,25,30],[1,0,5,15,20]],"labels":[[11,0,0,"bl"]]}')
            self.assertEqual(d['artifact']['status'],'passed')
            self.assertEqual(d['outline']['status'],'passed')
            self.assertEqual(d['outline']['upstream_bbox_probe']['status'],'passed')
            self.assertEqual(d['outline']['details']['width_nm'],35)
            self.assertEqual(d['top'],name)
            self.assertEqual(d['rects'],3)
            if binary():
                self.assertEqual(d['drc']['status'],'failed')
                self.assertGreater(d['drc']['details']['unwaived_violations'],0)
                self.assertGreaterEqual(len(d['drc']['details']['categories']),157)
                self.assertEqual(d['lvs']['status'],'failed')
                self.assertEqual(d['score'],0)
    @unittest.skipUnless(binary(),'requires KLayout CLI with Ruby DSL')
    def test_single_fet(self):
        """No reference layout. One synthetic NMOS is clean but not a 6T SRAM."""
        fixture={'rects':[[1,200,200,700,405],[2,0,0,900,605],[4,100,100,800,505],
                          [6,0,0,900,605],[9,425,100,475,505],[10,250,270,315,335],
                          [10,585,270,650,335],[11,210,250,355,360],[11,545,250,690,360]],
                 'labels':[[11,250,300,'bl'],[11,610,300,'br'],[9,450,150,'wl']]}
        d=self.run_candidate('cell_6t',json.dumps(fixture))
        self.assertEqual(d['drc']['status'],'passed')
        self.assertEqual(d['drc']['details']['violations'],0)
        self.assertGreaterEqual(len(d['drc']['details']['categories']),157)
        self.assertEqual(d['lvs']['status'],'failed')
        self.assertEqual(d['lvs']['details']['circuits'][0]['status'],'NoMatch')
    def test_invalid_format(self):
        d=self.run_candidate('sense_amp','{"rects":[],"labels":[]} then execute something')
        self.assertFalse(d['converted'])
        self.assertEqual(d['transport'],'failed')
        self.assertEqual(d['score'],None)
    def test_empty(self):
        d=self.run_candidate('write_driver','{"rects":[],"labels":[]}')
        self.assertEqual(d['artifact']['status'],'failed')
    def test_bounds(self):
        d=self.run_candidate('cell_6t','{"rects":[[11,0,0,100005,500]],"labels":[]}')
        self.assertEqual(d['outline']['status'],'failed')
        self.assertEqual(d['score'],0)
if __name__=='__main__':unittest.main()
