"""Local inventory only. Reads unpacked files, never connects to a DB or executes inputs."""
from __future__ import annotations
import argparse, codecs, csv, hashlib, io, json, os, re, stat, sys, warnings, zipfile
from collections import Counter
from pathlib import Path
from PIL import Image

HERE=Path(__file__).resolve().parent
FROZEN='e84287e02047603307266576992228d818ef7c09817e3bd53e493a7aa6f2e330'
def manifest():
 raw=(HERE/'manifest.json').read_bytes()
 if hashlib.sha256(raw).hexdigest()!=FROZEN:raise ValueError('manifest digest mismatch')
 return json.loads(raw)

def table(raw,header=False):
 if raw.startswith((codecs.BOM_UTF16_LE,codecs.BOM_UTF16_BE)):
  enc='utf-16'
 elif raw.startswith(codecs.BOM_UTF8):enc='utf-8-sig'
 else:
  try:raw.decode('utf8');enc='utf-8'
  except UnicodeDecodeError:enc='gb18030'
 text=raw.decode(enc)
 if '\0' in text or not text.strip():raise ValueError('binary_or_blank_csv')
 dialect=csv.Sniffer().sniff(text[:65536],delimiters=',;\t|')
 reader=csv.reader(io.StringIO(text,newline=''),dialect,strict=True)
 widths=Counter();blank=0;first=None
 for row in reader:
  if not row or all(not cell.strip() for cell in row):blank+=1;continue
  if first is None:first=row
  widths[len(row)]+=1
 if not first or len(widths)!=1 or min(widths)<2:raise ValueError('ambiguous_csv_shape')
 meta={'encoding_candidate':enc,'delimiter_candidate':dialect.delimiter,'nonempty_records_including_possible_header':sum(widths.values()),'blank_records':blank,'field_count':len(first)}
 if header:meta['first_record_declared_header_by_operator']=first
 return meta

def sql_profile(f):
 # Detect text and statement tokens without sending any data to a parser, server or interpreter.
 prefix=f.read(4);f.seek(0)
 if prefix.startswith((codecs.BOM_UTF16_LE,codecs.BOM_UTF16_BE)):choices=['utf-16']
 else:choices=['utf-8-sig','gb18030']
 for enc in choices:
  f.seek(0);decode=codecs.getincrementaldecoder(enc)();seen=False;lines=0;tail=''
  try:
   while True:
    buf=f.read(1024*1024)
    block=decode.decode(buf,final=not buf)
    if '\0' in block:raise ValueError('binary_sql')
    lines+=block.count('\n')
    if not seen:seen=bool(re.search(r'\b(?:CREATE\s+TABLE|INSERT\s+INTO|REPLACE\s+INTO|DROP\s+TABLE|ALTER\s+TABLE|COPY\s+\S+|SET\s+\S+|UPDATE\s+\S+)\b',tail+block,re.I))
    tail=block[-128:]
    if not buf:break
   if not seen:raise ValueError('unrecognized_sql_text')
   return {'encoding_candidate':enc,'line_feeds':lines,'sql_like_tokens':True,'executed':False}
  except UnicodeDecodeError:continue
 raise ValueError('unknown_sql_encoding')

def image_meta(f,expected):
 with warnings.catch_warnings():
  warnings.simplefilter('error',Image.DecompressionBombWarning)
  with Image.open(f,formats=[expected]) as img:
   meta=dict(width=img.width,height=img.height,mode=img.mode,format=img.format)
   if img.width*img.height>32_000_000:raise ValueError('image_review_required')
   img.verify()
  f.seek(0)
  with Image.open(f,formats=[expected]) as img:img.load()
 return meta

def inspect_file(path,expected_size=None,header=False):
 result={'name':path.name}
 try:
  if not stat.S_ISREG(path.lstat().st_mode):raise ValueError('not_regular')
  with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW),'rb')as f:
   size=os.fstat(f.fileno()).st_size
   result['bytes']=size
   if expected_size is not None and expected_size!=size:raise ValueError('byte_count_differs')
   if not size:raise ValueError('empty_input')
   if expected_size is None and size>64*1024**2:raise ValueError('image_review_required')
   dig=hashlib.sha256()
   for chunk in iter(lambda:f.read(1024*1024),b''):dig.update(chunk)
   result['sha256']=dig.hexdigest();f.seek(0)
   ext=path.suffix.lower()
   if ext=='.csv':m=table(f.read(),header)
   elif ext=='.sql':m=sql_profile(f)
   elif ext in ('.jpg','.jpeg','.png'):m=image_meta(f,'PNG'if ext=='.png'else 'JPEG')
   elif ext=='.pdf':
    if not f.read(5)==b'%PDF-':raise ValueError('pdf_magic')
    m={'signature_only':'PDF'}
   elif ext=='.docx':
    with zipfile.ZipFile(f) as z:
     if not {'word/document.xml','[Content_Types].xml'}<=set(z.namelist()):raise ValueError('docx_container')
    m={'container_only':'DOCX'}
   else:raise ValueError('unrecognized_type')
   result['metadata']=m
 except (OSError,UnicodeError,ValueError,csv.Error,zipfile.BadZipFile,Image.DecompressionBombWarning,Image.DecompressionBombError,SyntaxError,RuntimeError) as e:
  # Do not include decoded source rows, text snippets, or SQL statements in the report.
  result['error']=str(e) if type(e)==ValueError and re.fullmatch('[a-z_]+',str(e)) else type(e).__name__
 return result

def report(spec,root=None,header=False):
 result={'dataset':spec['name'],'id':spec['id'],'scope':spec['scope']or 'images + label.csv',
         'status':'not_obtained','ready_for_scoring':False,'released_to_model':False,'known_file_rows':[],
         'required_count':len(spec['required'])+spec.get('images',{}).get('count',0),'issues':[]}
 issues=result['issues']; files=result['known_file_rows']
 if root is None:return result
 root=Path(root)
 if root.is_symlink():issues.append('symlink_input');result['status']='review';return result
 if not root.exists():issues.append('path_absent');return result
 if not root.is_dir():issues.append('provide_an_unpacked_folder');result['status']='review';return result
 candidates=[];extras=[]
 def denied(e):issues.append('unreadable_directory')
 for parent,folders,names in os.walk(root,followlinks=False,onerror=denied):
  d=Path(parent)
  folders[:]=[x for x in folders if x!='__MACOSX']
  if any((d/name).is_symlink()for name in folders+names):issues.append('symlink_in_tree')
  if d.name==spec['scope'] or set(names)&set(spec['required']) or ('images'in spec and spec['images']['folder']in folders):
   candidates.append(d)
  extras.extend(d/n for n in names if n in spec['other_listed'])
 if not candidates:
  issues.append('no_matching_task_folder');result['status']='review' if len(issues)>1 else 'not_obtained';return result
 if len(candidates)!=1:issues.append('ambiguous_task_folders');result['status']='review';return result
 folder=candidates[0]
 names={p.name for p in folder.iterdir()if p.name!='.DS_Store' and not p.name.startswith('._')}
 missing=sorted(set(spec['required'])-names)
 if missing:result['missing']=missing;issues.append('missing_named_files')
 allowed=set(spec['required'])
 for name,size in spec['required'].items():
  if name in names:files.append(inspect_file(folder/name,size,header))
 if 'images'in spec:
  images=spec['images'];allowed.add(images['folder']);imgdir=folder/images['folder']
  if not imgdir.is_dir() or imgdir.is_symlink():issues.append('missing_image_folder')
  else:
   entries=sorted(x for x in imgdir.iterdir()if x.name!='.DS_Store'and not x.name.startswith('._'))
   allowed_ext='.'+images['extension'].lower()
   pics=[x for x in entries if x.suffix.lower()==allowed_ext]
   if len(entries)!=len(pics):issues.append('unexpected_image_entry')
   if len(pics)!=images['count']:issues.append('image_count_differs')
   meta=[inspect_file(x) for x in pics]
   hashes=[m['sha256']for m in meta if 'sha256'in m]
   shape=Counter((m['metadata']['width'],m['metadata']['height'],m['metadata']['mode'])for m in meta if 'metadata'in m)
   result['images']={'files_seen':len(pics),'catalog_has_individual_sizes':False,'same_bytes_repeats':len(hashes)-len(set(hashes)),
                     'shape_histogram':[list(k)+[n]for k,n in sorted(shape.items())]}
   files.extend(meta)
 if names-allowed:issues.append('unexpected_entries_in_task_folder')
 optional=[inspect_file(x,spec['other_listed'][x.name]) for x in sorted(extras)]
 if optional:result['other_catalog_files_supplied']=optional
 if any('error'in x for x in files+optional):issues.append('file_check_failed')
 result['status']='review' if issues else 'structure_checked'
 return result

def main():
 parser=argparse.ArgumentParser(description='只读检查本地数据，不生成模型题，不执行 SQL。')
 spec=manifest()
 for k,v in spec.items():parser.add_argument('--'+k,type=Path,help=v['name'])
 parser.add_argument('--declare-header',action='store_true',help='仅确认所选 CSV 首行全是列名时使用，输出实际首行文本')
 args=parser.parse_args()
 chosen={k:getattr(args,k)for k in spec if getattr(args,k) is not None}
 out={k:report(spec[k],path,args.declare_header) for k,path in (chosen or dict.fromkeys(spec)).items()}
 print(json.dumps(out,ensure_ascii=False,indent=2))
 return 0 if all(v['status']=='structure_checked'for v in out.values())else 2
if __name__=='__main__':sys.exit(main())
