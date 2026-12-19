"""Fresh, source-selected local HTML handoff; HTTP is not browser acceptance."""
from pathlib import Path
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
import argparse, hashlib, json, re, uuid
from urllib.parse import quote, unquote, urljoin, urlsplit
from bs4 import BeautifulSoup
import zo_html_preview as preview
from zo_html_dependencies import preview_files
from zo_discovery_cards import LIBRARY as DISCOVERY_LIBRARY

ROOT=preview.ROOT
MAX_AGE=600
FILE_CHECK_WORKERS=4
COVER_LIBRARY='content/thpt/on_thi_toan_thpt/tot_nghiep_thpt/2027/_quy_trinh/anh_bia'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def now():return datetime.now(timezone.utc).timestamp()
def local(root,path):
 p=(Path(root)/path).resolve()
 if not p.is_relative_to(Path(root).resolve()) or not p.is_file():raise ValueError('Missing or outside repository: '+str(path))
 return p
def latest(root,authority):
 p=local(root,authority)
 # The operating document lists the current preview before historical entries.
 # Never infer freshness from an audit folder name or filesystem timestamp.
 locations='docs|_audit|'+re.escape(COVER_LIBRARY)+'|'+re.escape(DISCOVERY_LIBRARY.as_posix())
 match=re.search(rf'http://127\.0\.0\.1:(\d+)/((?:{locations})/[^\s)<>"\']+\.html)',p.read_text(encoding='utf-8'))
 if not match:raise ValueError('Authority has no explicit current localhost preview')
 return preview.page_path(root,unquote(match[2])),int(match[1])
def save(path,data):
 path=Path(path)
 if path.exists():raise ValueError('Use a NEW handoff report; retain previous evidence')
 path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def prepare(root,authority,report,*,anchor=None):
 root=Path(root).resolve();entry,port=latest(root,authority)
 if Path(report).exists():raise ValueError('Use a NEW handoff report; retain previous evidence')
 doc=BeautifulSoup(entry.read_text(encoding='utf-8'),'html.parser');pages={entry}
 if anchor is not None:
  course=root/'docs/content/thpt/on_thi_toan_thpt'
  if not entry.is_relative_to(course) or len(doc.find_all(id=anchor))!=1:
   raise ValueError('--anchor requires a unique ID on the current course HTML page')
 else:
  for link in doc.select('a[href]'):
   u=urlsplit(link['href'])
   if u.scheme or u.netloc or not u.path:continue
   p=(entry.parent/unquote(u.path)).resolve()
   declared=link.has_attr('data-course-page') and p.is_relative_to(root/'docs')
   if (p.is_relative_to(entry.parent) or declared) and p.suffix.lower()=='.html':pages.add(preview.page_path(root,p))
 state=preview.ensure_preview(root,entry,port)
 files=preview_files(root,pages,follow_html_links=anchor is None)
 origin=f'http://127.0.0.1:{port}/'
 page_urls={origin+quote(p.relative_to(root).as_posix()):p.relative_to(root).as_posix() for p in pages}
 state_urls={}
 for p in pages:
  d=doc if p==entry else BeautifulSoup(p.read_text(encoding='utf-8'),'html.parser')
  page_url=origin+quote(p.relative_to(root).as_posix())
  for link in d.select('a[href]'):
   href=urljoin(page_url,link['href'])
   target=urlsplit(href)
   canonical=target._replace(query='',fragment='').geturl()
   if (target.query or target.fragment) and canonical in page_urls:
    state_urls[href]=page_urls[canonical]
  # HTML permits omitted body tags; inspect learner text, not explicit syntax.
  content=BeautifulSoup(str(d.body or d.html or d),'html.parser')
  for ignored in content.select('head,script,style'):ignored.decompose()
  if len(content.get_text(' ',strip=True))<20:raise ValueError('Empty/error preview: '+str(p))
  for n in d.select('img[src],script[src],link[rel=stylesheet][href]'):
   u=urlsplit(n.get('src',n.get('href','')))
   if u.scheme or u.netloc or not u.path:continue
   target=(root/unquote(u.path).lstrip('/')).resolve() if u.path.startswith('/') else (p.parent/unquote(u.path)).resolve()
   files.add(local(root,target))
 records={p.relative_to(root).as_posix():{'sha256':sha(p),'url':origin+quote(p.relative_to(root).as_posix())} for p in files}
 def check_http(entry):
  path,item=entry
  if not preview.matches(item['url'],item['sha256']):raise ValueError('HTTP does not serve current file: '+path)
 with ThreadPoolExecutor(max_workers=FILE_CHECK_WORKERS) as pool:
  for _ in pool.map(check_http,records.items()):pass
 data={'schema_version':1,'nonce':str(uuid.uuid4()),'prepared_at':now(),'authority':str(Path(authority).as_posix()),'entry':entry.relative_to(root).as_posix(),'url':state['url'],'port':port,'pages':[p.relative_to(root).as_posix() for p in sorted(pages)],'files':records,'shortcut':preview.shortcut(root,entry,port),'handoff_ready':False,'browser_confirmation_required':True}
 if anchor is not None:
  data['target_url']=data['url']+'#'+quote(anchor,safe='')
  state_urls[data['target_url']]=data['entry']
 data['state_urls']=dict(sorted(state_urls.items()))
 save(report,data);return data
def verify_live(root,data,clock=None):
 age=(now() if clock is None else clock)-data['prepared_at']
 if not 0<=age<=MAX_AGE:raise ValueError('Handoff expired; prepare and observe again before delivery')
 entry,port=latest(root,data['authority'])
 if entry.relative_to(Path(root).resolve()).as_posix()!=data['entry'] or port!=data['port']:raise ValueError('Current preview changed; historical handoff rejected')
 def check_file(entry):
  path,item=entry
  if sha(local(root,path))!=item['sha256']:raise ValueError('Preview changed after preparation: '+path)
  if not preview.matches(item['url'],item['sha256']):raise ValueError('Server stopped or wrong HTTP content: '+path)
 with ThreadPoolExecutor(max_workers=FILE_CHECK_WORKERS) as pool:
  for _ in pool.map(check_file,data['files'].items()):pass
def verify_browser_url(data,visit):
 path=visit['page'];url=visit.get('url');item=data['files'].get(path)
 if path not in data['pages'] or not item:raise ValueError('Browser URL is not a current declared page')
 if url==item['url']:return
 if data.get('state_urls',{}).get(url)!=path:raise ValueError('Browser URL is not a current declared page')
 if not preview.matches(url,item['sha256']):raise ValueError('Server stopped or wrong HTTP content for browser URL: '+url)
def confirm(root,prepared,evidence,output):
 data=json.loads(Path(prepared).read_text(encoding='utf-8'));verify_live(root,data)
 observed=json.loads(Path(evidence).read_text(encoding='utf-8'))
 if observed.get('nonce')!=data['nonce']:raise ValueError('Browser evidence belongs to another handoff')
 if not data['prepared_at']<=observed.get('observed_at',0)<=now():raise ValueError('Browser observation must follow preparation')
 required={data['entry']}
 if len(data['pages'])>1:required.add(next(p for p in data['pages'] if p!=data['entry']))
 seen=set();proof=[]
 for visit in observed.get('visits',[]):
  verify_browser_url(data,visit)
  snapshot=local(root,visit['snapshot']);shot=local(root,visit['screenshot']);text=snapshot.read_text(encoding='utf-8');title=visit.get('title','')
  if not title or title not in text or unquote(visit['url']).removeprefix('http://') not in unquote(text).replace('http://',''):raise ValueError('Snapshot must show the actual URL and page title')
  if any(s in text.lower() for s in ['err_connection_refused','err_empty_response','this site can’t be reached','không thể truy cập trang web']):raise ValueError('Browser shows an error')
  image=shot.read_bytes()
  if not (image.startswith(b'\x89PNG\r\n\x1a\n') or image.startswith(b'\xff\xd8\xff') and image.endswith(b'\xff\xd9')):raise ValueError('Actual PNG/JPEG browser screenshot required')
  if visit.get('visible_content_confirmed') is not True:raise ValueError('Browser content has not been observed')
  seen.add(visit['page']);proof.append(dict(visit,snapshot_sha256=sha(snapshot),screenshot_sha256=sha(shot)))
 if not required<=seen:raise ValueError('Observe entry and a real content page, not just the hub')
 if data.get('target_url') and not any(v['url']==data['target_url'] for v in proof):
  raise ValueError('Observe the requested section URL')
 data.update(handoff_ready=True,browser_confirmation_required=False,confirmed_at=now(),browser_evidence=proof,owner_acceptance=False,published=False)
 save(output,data);return data
def check(root,path):
 data=json.loads(Path(path).read_text(encoding='utf-8'))
 if data.get('handoff_ready') is not True or not data.get('browser_evidence'):raise ValueError('HTTP-only or browser-requested status is NOT handoff-ready')
 verify_live(root,data)
 for visit in data['browser_evidence']:
  verify_browser_url(data,visit)
  for name in ['snapshot','screenshot']:
   if sha(local(root,visit[name]))!=visit[name+'_sha256']:raise ValueError('Browser evidence changed')
 return data
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('command',choices=['prepare','confirm','check']);p.add_argument('--authority');p.add_argument('--report',type=Path,required=True);p.add_argument('--evidence',type=Path);p.add_argument('--output',type=Path)
 p.add_argument('--anchor',help='Prepare one changed section of the current course page by HTML ID')
 a=p.parse_args()
 try:
  for dest in [a.report,a.output]:
   if dest is not None and not dest.resolve().is_relative_to(ROOT/'_audit'):raise ValueError('Handoff reports must live under repository/_audit')
  if a.command=='prepare':
   if not a.authority:raise ValueError('--authority required')
   d=prepare(ROOT,a.authority,a.report,anchor=a.anchor)
  elif a.anchor is not None:raise ValueError('--anchor is only for prepare')
  elif a.command=='confirm':
   if not a.evidence or not a.output:raise ValueError('--evidence and --output required')
   d=confirm(ROOT,a.report,a.evidence,a.output)
  else:d=check(ROOT,a.report)
  print(json.dumps(dict(url=d.get('target_url',d['url']),handoff_ready=d['handoff_ready'],browser_confirmation_required=d['browser_confirmation_required']),ensure_ascii=False));return 0
 except (ValueError,OSError,KeyError) as e:print(str(e),file=__import__('sys').stderr);return 1
if __name__=='__main__':raise SystemExit(main())
