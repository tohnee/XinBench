"""Scratch fixtures live in an isolated directory and do not correspond to original device data."""
from pathlib import Path
import tempfile,unittest,copy,json,ast
from PIL import Image
import inspect_local as mod
import manifest as src

class LocalTests(unittest.TestCase):
 def setUp(self):
  self.s=mod.manifest()
  self.temp=tempfile.TemporaryDirectory(dir=mod.HERE)
  self.addCleanup(self.temp.cleanup)
  self.d=Path(self.temp.name)
 def test_anchor(self):
  if src.sources.is_dir():self.assertEqual(src.generate(),self.s)
  self.assertEqual([len(self.s[k]['required']) for k in ('sem','gaa','nand','amr')],[1,9,6,10])
  self.assertEqual(self.s['sem']['images']['count'],1150)
  self.assertEqual(self.s['sem']['required']['label.csv'],20604)
  self.assertEqual(self.s['amr']['required']['agv_status_log.sql'],162611897)
 def test_no_original(self):
  actual={k:mod.report(spec)for k,spec in self.s.items()}
  self.assertEqual(actual,json.loads((mod.HERE/'status.json').read_text()))
  self.assertEqual({v['status'] for v in actual.values()},{'not_obtained'})
  for spec in self.s.values():
   self.assertFalse(mod.report(spec,self.d)['ready_for_scoring'])
 def test_csv(self):
  for key,sep,enc in [('gaa',',','utf-8-sig'),('nand','\t','gb18030')]:
   spec=copy.deepcopy(self.s[key]);folder=self.d/spec['scope'];folder.mkdir()
   for name in spec['required']:
    data=('列甲'+sep+'列乙\nabc'+sep+'123\n').encode(enc)
    (folder/name).write_bytes(data)
    spec['required'][name]=len(data)
   out=mod.report(spec,folder)
   self.assertEqual(out['status'],'structure_checked')
   self.assertNotIn('列甲',json.dumps(out,ensure_ascii=False))
   self.assertEqual(out['known_file_rows'][0]['metadata']['field_count'],2)
   self.assertEqual(mod.report(spec,folder,True)['known_file_rows'][0]['metadata']['first_record_declared_header_by_operator'],['列甲','列乙'])
   (folder/name).write_bytes(b'no')
   self.assertIn('file_check_failed',mod.report(spec,folder)['issues'])
   (folder/name).rename(folder/'wrong.csv')
   self.assertIn('missing_named_files',mod.report(spec,folder)['issues'])
 def test_sem(self):
  spec=copy.deepcopy(self.s['sem']);spec['images']['count']=2
  d=self.d/'images';d.mkdir()
  Image.new('L',(20,12),32).save(d/'one.jpg')
  (d/'two.jpg').write_bytes((d/'one.jpg').read_bytes())
  data=b'a,b\n1,2\n'
  (self.d/'label.csv').write_bytes(data);spec['required']['label.csv']=len(data)
  o=mod.report(spec,self.d)
  self.assertEqual(o['status'],'structure_checked')
  self.assertEqual(o['images']['shape_histogram'],[[20,12,'L',2]])
  self.assertEqual(o['images']['same_bytes_repeats'],1)
  Image.new('L',(20,12)).save(d/'two.jpg',format='PNG')
  self.assertIn('file_check_failed',mod.report(spec,self.d)['issues'])
 def test_sql_text_only(self):
  spec=copy.deepcopy(self.s['amr'])
  for name in spec['required']:
   p=self.d/name
   if name.endswith('sql'):p.write_bytes(b"DROP TABLE fixture;\n-- private-marker\n")
   else:Image.new('L',(12,11)).save(p)
   spec['required'][name]=p.stat().st_size
  out=mod.report(spec,self.d)
  self.assertEqual(out['status'],'structure_checked')
  self.assertFalse(any(x['metadata'].get('executed') for x in out['known_file_rows']))
  self.assertNotIn('private-marker',json.dumps(out))
  (self.d/'agv.sql').write_bytes(b'\0'*spec['required']['agv.sql'])
  self.assertEqual(mod.report(spec,self.d)['status'],'review')
  code=ast.parse(Path(mod.__file__).read_text())
  self.assertFalse(any(isinstance(n,ast.Attribute)and n.attr in {'connect','execute','executescript','system','popen'} for n in ast.walk(code)))
 def test_symlink_and_duplicate_folder(self):
  spec=self.s['gaa']
  for i in ['a','b']:
   folder=self.d/i/spec['scope'];folder.mkdir(parents=True)
  self.assertIn('ambiguous_task_folders',mod.report(spec,self.d)['issues'])
  f=folder/next(iter(spec['required']))
  f.symlink_to(mod.HERE/'manifest.json')
  self.assertIn('symlink_in_tree',mod.report(spec,folder)['issues'])
 def test_body_is_not_header(self):
  with self.assertRaises(Exception):mod.table(b'\x00not-a-csv')
  self.assertNotIn('first_record_declared_header_by_operator',mod.table(b'3,2\n5,1\n'))

if __name__=='__main__':unittest.main()
