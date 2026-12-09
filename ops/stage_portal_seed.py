"""Install the public BITwiki portal seed on a verified staging copy; defaults to read-only preflight."""
import argparse,base64,csv,hashlib,io,json,re,subprocess,sys,tarfile,tempfile
from pathlib import Path,PurePosixPath
parser=argparse.ArgumentParser(description=__doc__)
for name in ('commit','manifest_sha256','container','server','editor','expected_revisions'):
 parser.add_argument(name)
parser.add_argument('--apply',action='store_true')
args=parser.parse_args()
sha,site=args.commit,args.container
assert re.fullmatch('[0-9a-f]{40}',sha)
assert re.fullmatch('[0-9a-f]{64}',args.manifest_sha256)
assert re.fullmatch('[A-Za-z0-9][A-Za-z0-9_.-]*',site)
# Treat a public production deployment as outside this workflow.
if not re.fullmatch(r'http://(?:127\.0\.0\.1|10(?:\.[0-9]{1,3}){3}|192\.168(?:\.[0-9]{1,3}){2})(?::[0-9]{1,5})?',args.server):
 raise SystemExit('The staging origin must be a private HTTP address')
mw=['docker','exec','-i','-w','/var/www/mediawiki/w',site,'php','maintenance/run.php']
def run(args,data=None):
 p=subprocess.run(args,input=data,capture_output=True,check=False)
 if p.returncode:
  raise SystemExit(f'{args[-1]} failed ({p.returncode}): '+(p.stdout+p.stderr).decode(errors='replace')[-1800:])
 return p.stdout
def js(v): return json.dumps(v,ensure_ascii=True)
def evalmw(code):
 marker='BW_RESULT:'
 o=run(mw+['eval'],code.encode()).decode()
 return json.loads(next(l[len(marker):] for l in o.splitlines() if l.startswith(marker)))
def state(titles):
 names='$names=[]\n'+''.join('$names[]='+js(x)+'\n' for x in titles)
 return evalmw(r'$svc=MediaWiki\MediaWikiServices::getInstance()'+'\n'+
 '$out=[]\n'+names+
 'foreach ($names as $n) { $t=Title::newFromText($n); $r=$svc->getRevisionLookup()->getRevisionByTitle($t); $c=$r ? ContentHandler::getContentText($r->getContent("main")) : ""; $f=$t->getNamespace()===NS_FILE ? $svc->getRepoGroup()->findFile($t) : false; $out[$n]=[$r ? $r->getId() : 0,base64_encode((string)$c),$f ? $f->getSha1() : null]; }\n'+
 'echo "BW_RESULT:".json_encode([$wgSitename,$wgServer,$out]).PHP_EOL\n')
def data(v): return base64.b64decode(v[1]).decode()
def digest(s): return hashlib.sha256(s).hexdigest()
def base36num(n):
 a='0123456789abcdefghijklmnopqrstuvwxyz'; o=''
 while n: n,k=divmod(n,36);o=a[k]+o
 return o
known=json.loads(args.expected_revisions)
assert set(known)<= {'Main Page','Portal:Materials science','Template:Domain dashboard','Template:Domain dashboard/styles.css'} and all(isinstance(v,int) and v>0 for v in known.values())
with tempfile.TemporaryDirectory(prefix='bw-portal-seed-') as dd:
 d=Path(dd); archive=d/'source.tar.gz'
 run(['curl','--fail','--silent','--show-error','--location','--retry','2','--max-time','75','-o',str(archive),'https://codeload.github.com/bitwikiorg/wiki-content/tar.gz/'+sha])
 with tarfile.open(archive) as tf:
  pre='wiki-content-'+sha+'/'
  def blob(path):
   if PurePosixPath(path).is_absolute() or '..' in PurePosixPath(path).parts:raise ValueError('bad source path')
   f=tf.extractfile(pre+path)
   if f is None: raise ValueError('not file: '+path)
   return f.read()
  raw=blob('ops/portal-seed.tsv')
  rows=list(csv.DictReader(io.StringIO(raw.decode()),delimiter='\t'))
  assert len(rows)==34 and len({r['mediawiki_title'] for r in rows})==34
  assert [sum(x['role']==y for x in rows) for y in ['template','example','styles','component','media']]==[7,7,7,5,8]
  files={r['mediawiki_title']:blob(r['repo_path']) for r in rows}
 assert digest(raw)==args.manifest_sha256
 print('Pulled immutable GitHub commit; manifest verified',sha,flush=True)
 name,url,prev=state(list(files))
 if name!='BITwiki' or url!=args.server: raise SystemExit('Wrong wiki; no writes')
 stage_original=data(prev['Main Page'])
 canonical=files['Main Page'].decode()
 invocation=re.search(r'(?ms)^\{\{Main page portal\n.*?^\}\}',canonical).group()
 if invocation not in stage_original:
  stage_new,n=re.subn(r'(?m)^(\{\{\s*(?:Template:)?BITwiki[_ ]header[_ ]element\s*\}\})$',lambda m:m.group(1)+'\n\n'+invocation,stage_original,count=1,flags=re.I)
  if n!=1: raise SystemExit('Cannot identify staging homepage header; no writes')
 else: stage_new=stage_original
 files['Main Page']=stage_new.encode()
 pending=[]
 for row in rows:
  role,t=row['role'],row['mediawiki_title']
  v=prev[t]
  if role=='media':
   mediahash=base36num(int(hashlib.sha1(files[t]).hexdigest(),16))
   if v[2] and str(v[2]).lstrip('0')==mediahash:continue
   if v[0] or v[2]: raise SystemExit('File name collision: '+t)
  else:
   if data(v).rstrip()==files[t].decode().rstrip():continue
   if v[0]!=known.get(t,0): raise SystemExit(f'Revision changed or name collision: {t} {v[0]} (expected {known.get(t,0)})')
  pending.append(row)
 print('Preflight passed: exact target and revision checks; pending',len(pending),flush=True)
 if not args.apply: raise SystemExit(0)
 media=[x for x in pending if x['role']=='media']
 if media:
  desk=d/'media';desk.mkdir()
  for row in media:
   t=row['mediawiki_title'];(desk/t.split(':',1)[1]).write_bytes(files[t])
  inside=run(['docker','exec',site,'mktemp','-d','/tmp/bw-portal-media.XXXXXX']).decode().strip()
  try:
   run(['docker','cp',str(desk)+'/.',site+':'+inside+'/'])
   print(run(mw+['importImages',inside,'--extensions','png','--skip-dupes','--user',args.editor,'--comment','BITwiki original schematic artwork for the Materials Science portal']).decode()[-2500:],flush=True)
  finally:
   run(['docker','exec',site,'rm','-f','--',*[inside+'/'+x.name for x in desk.iterdir()]])
   run(['docker','exec',site,'rmdir','--',inside])
 for row in pending:
  t=row['mediawiki_title']
  if row['role']=='media': continue
  prior=state([t])[2][t][0]
  if prior!=prev[t][0]: raise SystemExit(f'Revision moved during staging: {t}')
  edit=run(mw+['edit','--nocreate' if prior else '--createonly','--user',args.editor,'--summary','Seed approved BITwiki portal package '+sha[:8],t],files[t])
  print('Saved',t,edit.decode().strip(),flush=True)
 _,_,after=state(list(files))
 evidence={}
 for row in rows:
  t=row['mediawiki_title'];v=after[t]
  if row['role']=='media':
   if not v[2] or str(v[2]).lstrip('0')!=base36num(int(hashlib.sha1(files[t]).hexdigest(),16)):
    raise SystemExit('Image digest missing or changed: '+t)
  elif data(v).rstrip()!=files[t].decode().rstrip():raise SystemExit('Wikitext verification failed: '+t)
  evidence[t]=v[0]
 print('All 34 sources and artwork verified against expected content; Main Page preserved apart from nav',flush=True)
 markers={'Main Page':'bw-home-entry','Portal:Materials science':'bwh','Portal:Community':'bwc2-dashboard','Portal:Internals':'bwb-portal','Portal:Tools':'bw-tools','Portal:General Reference':'bwr','Portal:Open problems':'bwp'}
 for t,needle in markers.items():
  h=run(mw+['parse','--quiet','--title',t],files[t]).decode(errors='replace')
  if not re.search(r'class="[^"]*\b'+re.escape(needle)+r'\b',h): raise SystemExit('Native parse did not produce expected portal markup: '+t)
  if t=='Portal:Materials science':
   if len(re.findall(r'<img\b',h))<8: raise SystemExit('Materials Science missing artwork in render')
  print('Rendered',t,'revision',evidence[t],flush=True)
 print('BW_COMPLETE '+json.dumps({'commit':sha,'principal_revisions':{t:evidence[t] for t in markers},'templates':[{'title':r['mediawiki_title'],'revision':evidence[r['mediawiki_title']]} for r in rows if r['role']=='template'],'artwork':8}),flush=True)
