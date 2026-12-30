import unittest
from score36 import score36
from engine.common import pack,read,ROOT
class TestJoinedScoring(unittest.TestCase):
    def test_two_sets(self):
        actual=read(ROOT/'results/verdicts.json')+read(ROOT/'lab/results/verdicts.json')
        sample=[pack(dict(id=v['id'],answer=v['answer']))for v in actual][::-1]
        a=score36([sample[:18],sample[18:]])
        self.assertEqual([v['passed']for v in actual],[v['passed']for v in a['rows']])
        self.assertEqual(a['overall']['strict'],27)
        self.assertEqual(a['hidden_decisions']['strict'],4)
        self.assertEqual(a['hidden_decisions']['n'],11)
        self.assertEqual([v['answer_sha256']for v in actual],[v['answer_sha256'] for v in a['rows']])
    def test_incomplete(self):
        bad=pack({'id':'XB2-PIXEL-05','answer':'null'})
        a=score36([[bad]])['overall']
        self.assertIsNone(a['pass_fraction'])
        self.assertEqual(a['failed'],1)
        self.assertEqual(a['missing'],35)
        with self.assertRaises(ValueError):score36([[bad],[bad]])
    def test_precision(self):
        from exam import cases,score
        from exact_guard import checked
        from engine.grade import assess
        checks=[]
        for r in cases().values():
            if r['kind']=='exact' and 0 in r['answer']:
                raw='['+','.join('1e-2000000' if v==0 else pack(v).decode() for v in r['answer'])+']'
                self.assertFalse(checked(assess,r,raw)['passed'])
                checks.append(pack(dict(id=r['id'],answer=raw)))
        self.assertGreaterEqual(len(checks),4)
        self.assertEqual(score(checks)['summary']['failed'],len(checks))
    def test_extra_nested_field_stops_exam(self):
        from unittest.mock import patch
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from release import paper
        import json
        with TemporaryDirectory()as d:
            p=Path(d);(p/'lab').mkdir()
            (p/'public.jsonl').write_bytes((ROOT/'public.jsonl').read_bytes())
            sheet=(ROOT/'lab/public.jsonl').read_bytes().splitlines()
            line=json.loads(sheet[0]);line['images'][0]['answer']='forbidden';sheet[0]=pack(line)
            (p/'lab/public.jsonl').write_bytes(b'\n'.join(sheet)+b'\n')
            with patch('release.ROOT',p),patch('release.OUT',p):
                with self.assertRaisesRegex(ValueError,'public exam drift'):paper()
                self.assertFalse(list(p.glob('*.zip')))
