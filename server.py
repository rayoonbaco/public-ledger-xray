"""Bounded, on-demand source monitor. No automatic factual publication."""
import concurrent.futures as cf
import hashlib, json, os, re, threading, time
from datetime import datetime, timezone
from html.parser import HTMLParser
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
ROOT=Path(__file__).resolve().parent
SOURCES={
 'Inspector General reports':'https://oig.usaid.gov/our-work',
 'Inspector General investigations':'https://oig.usaid.gov/our-work/investigations',
 'Government Accountability Office':'https://www.gao.gov/search?search_api_fulltext=USAID',
 'Department of Justice':'https://www.justice.gov/news?search_api_fulltext=USAID',
 'Congressional records':'https://www.govinfo.gov/',
 'Federal aid datasets':'https://foreignassistance.gov/data',
 'Federal award records':'https://www.usaspending.gov/',
 'Historical archive':'https://usaid.com/',
 'Congressional legislation':'https://www.congress.gov/',
}
HOSTS={urlsplit(u).hostname for u in SOURCES.values()}
STATE=Path(os.environ.get('LEDGER_STATE',str(ROOT/'runtime'/'scan.json')))
LOCK=threading.Lock(); LAST=0; TTL=300

def now(): return datetime.now(timezone.utc).isoformat()
def canonical(url):
 p=urlsplit(url)
 return urlunsplit((p.scheme,p.netloc,p.path.rstrip('/') or '/',p.query,''))
class NoRedirect(HTTPRedirectHandler):
 def redirect_request(self,*a,**k): return None
class Links(HTMLParser):
 def __init__(self): super().__init__(convert_charrefs=True); self.href=None; self.parts=[]; self.links=[]
 def handle_starttag(self,tag,attrs):
  if tag=='a': self.href=dict(attrs).get('href'); self.parts=[]
 def handle_data(self,data):
  if self.href: self.parts.append(data)
 def handle_endtag(self,tag):
  if tag=='a' and self.href:
   self.links.append((self.href,' '.join(' '.join(self.parts).split()))); self.href=None

def extract(url,html):
 p=Links();p.feed(html); found={}
 for href,title in p.links:
  target=canonical(urljoin(url,href)); parts=urlsplit(target)
  if parts.scheme!='https' or parts.hostname!=urlsplit(url).hostname or len(title)<24: continue
  if not re.search(r'usaid|foreign assistance|foreign aid|aid award|international development',title,re.I): continue
  if re.search(r'privacy policy|accessibility|contact us',title,re.I): continue
  found[target]=title[:300]
 return dict(list(found.items())[:100])

def fetch(url):
 req=Request(url,headers={'User-Agent':'PublicLedgerXRay/1.0 source-monitor contact via site owner','Accept':'text/html'})
 with build_opener(NoRedirect()).open(req,timeout=7) as r:
  if 'html' not in r.headers.get('Content-Type',''): raise ValueError('Unsupported content type')
  raw=r.read(2_000_001)
  if len(raw)>2_000_000: raise ValueError('Response exceeds scan limit')
  return raw.decode(r.headers.get_content_charset() or 'utf-8',errors='replace')

def scan_one(name,url,previous,known,fetcher):
 try:
  links=extract(url,fetcher(url)); old=previous.get('links',{}) if previous else {}
  # First scan is discovery, not proof of new publication.
  candidates=[{'title':title,'url':u,'kind':('changed listing title' if u in old else 'newly observed link' if previous else 'first-scan discovery')} for u,title in links.items() if (u not in known and (u not in old or old[u]!=title)) or (u in old and old[u]!=title)]
  return {'source':name,'url':url,'status':'checked' if links else 'no matching links; coverage uncertain','checked_at':now(),'links':links,'candidates':candidates}
 except Exception as e:
  return {'source':name,'url':url,'status':'unavailable','checked_at':now(),'error':type(e).__name__,'links':previous.get('links',{}) if previous else {},'candidates':[]}

def scan(previous=None,fetcher=fetch,sources=SOURCES):
 previous=previous or {}; prior={s['source']:s for s in previous.get('sources',[]) if s['status']!='unavailable' or s.get('links')}
 known={canonical(r['source']) for r in json.loads((ROOT/'site/evidence.json').read_text())}
 with cf.ThreadPoolExecutor(max_workers=5) as pool:
  rows=list(pool.map(lambda item:scan_one(*item,prior.get(item[0]),known,fetcher),sources.items()))
 # Preserve pending discoveries across refreshes, deduplicate by URL/title.
 pending={(x['url'],x['title']):x for x in previous.get('pending',[])}
 for row in rows:
  for c in row['candidates']: pending[(c['url'],c['title'])]={**c,'source':row['source'],'observed_at':row['checked_at']}
 return {'scanned_at':now(),'sources':rows,'pending':list(pending.values())[-500:],'note':'Candidate links only; not verified findings. Publication dates and contents require review. No evidence records changed.'}

def load():
 try:return json.loads(STATE.read_text())
 except (OSError,ValueError):return {}
def save(data):
 STATE.parent.mkdir(parents=True,exist_ok=True); tmp=STATE.with_suffix('.tmp');tmp.write_text(json.dumps(data,indent=2));os.replace(tmp,STATE)
class Handler(BaseHTTPRequestHandler):
 def send(self,data,ctype,status=200):
  self.send_response(status);self.send_header('Content-Type',ctype);self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(data)
 def js(self,d,status=200): self.send(json.dumps(d).encode(),'application/json',status)
 def do_GET(self):
  if self.path=='/api/status':return self.js(load())
  if self.path=='/health':return self.js({'ok':True})
  files={'/':'index.html','/index.html':'index.html','/evidence.csv':'evidence.csv','/evidence.json':'evidence.json','/people.json':'people.json','/map-records.json':'map-records.json'}
  if self.path not in files:return self.js({'error':'Not found'},404)
  name=files[self.path];self.send((ROOT/'site'/name).read_bytes(),{'html':'text/html; charset=utf-8','csv':'text/csv; charset=utf-8','json':'application/json'}[name.split('.')[-1]])
 def do_POST(self):
  global LAST
  if self.path!='/api/refresh':return self.js({'error':'Not found'},404)
  if self.headers.get('Origin') and urlsplit(self.headers['Origin']).netloc!=self.headers.get('Host'):return self.js({'error':'Cross-origin request refused'},403)
  if not LOCK.acquire(False):return self.js({'error':'A scan is already running'},429)
  try:
   prior=load()
   if time.monotonic()-LAST<TTL and prior:return self.js({**prior,'cached':True})
   LAST=time.monotonic(); result=scan(prior);save(result);self.js(result)
  except Exception:return self.js({'error':'Scan could not be saved or completed'},503)
  finally:LOCK.release()
if __name__=='__main__':
 ThreadingHTTPServer((os.environ.get('LEDGER_HOST','127.0.0.1'),int(os.environ.get('PORT','8765'))),Handler).serve_forever()
