#!/usr/bin/env python3
"""Generate a Python + HTML/CSS/JS starter from a validated Lumos contract."""
import argparse,json
from pathlib import Path
from validate_project import validate
APP="""import json,os,sqlite3
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs,urlparse
ROOT=Path(__file__).resolve().parent; WEB=ROOT/'web'; DB=Path(os.environ.get('APP_DB_PATH',ROOT/'data'/'app.sqlite3'))
class NoteStore:
 def __init__(self,path=DB):
  self.path=Path(path); self.path.parent.mkdir(parents=True,exist_ok=True)
  with self.db() as c:c.execute('CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY,title TEXT NOT NULL,body TEXT NOT NULL DEFAULT "")')
 def db(self):
  c=sqlite3.connect(self.path);c.row_factory=sqlite3.Row;return c
 def list(self,q=''):
  with self.db() as c:r=c.execute('SELECT * FROM notes WHERE title LIKE ? OR body LIKE ? ORDER BY id DESC',(f'%{q}%',f'%{q}%')).fetchall()
  return [dict(x) for x in r]
 def save(self,title,body='',note_id=None):
  if not title.strip():raise ValueError('Title is required')
  with self.db() as c:
   if note_id is None:cur=c.execute('INSERT INTO notes(title,body) VALUES(?,?)',(title.strip(),body));note_id=cur.lastrowid
   else:
    cur=c.execute('UPDATE notes SET title=?,body=? WHERE id=?',(title.strip(),body,int(note_id)))
    if not cur.rowcount:raise KeyError(note_id)
   return dict(c.execute('SELECT * FROM notes WHERE id=?',(note_id,)).fetchone())
 def delete(self,n):
  with self.db() as c:r=c.execute('DELETE FROM notes WHERE id=?',(int(n),))
  if not r.rowcount:raise KeyError(n)
def handler(store):
 class H(BaseHTTPRequestHandler):
  def reply(self,x,status=200):
   b=json.dumps(x).encode();self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
  def body(self):
   n=int(self.headers.get('Content-Length','0'))
   if n>1000000:raise ValueError('Request too large')
   return json.loads(self.rfile.read(n) or b'{}')
  def do_GET(self):
   p=urlparse(self.path)
   if p.path=='/api/notes':return self.reply(store.list(parse_qs(p.query).get('q',[''])[0]))
   f=(WEB/('index.html' if p.path=='/' else p.path.lstrip('/'))).resolve()
   if WEB.resolve() not in f.parents or not f.is_file():return self.send_error(404)
   b=f.read_bytes();self.send_response(200);self.send_header('Content-Type',{'.html':'text/html','.css':'text/css','.js':'text/javascript'}.get(f.suffix,'application/octet-stream'));self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
  def do_POST(self):
   if urlparse(self.path).path!='/api/notes':return self.send_error(404)
   try:x=self.body();return self.reply(store.save(x.get('title',''),x.get('body','')),201)
   except (ValueError,json.JSONDecodeError) as e:return self.reply({'error':str(e)},400)
  def do_PUT(self):
   import re
   m=re.fullmatch(r'/api/notes/(\\d+)',urlparse(self.path).path)
   if not m:return self.send_error(404)
   try:x=self.body();return self.reply(store.save(x.get('title',''),x.get('body',''),int(m.group(1))))
   except KeyError:return self.reply({'error':'Not found'},404)
   except (ValueError,json.JSONDecodeError) as e:return self.reply({'error':str(e)},400)
  def do_DELETE(self):
   import re
   m=re.fullmatch(r'/api/notes/(\\d+)',urlparse(self.path).path)
   if not m:return self.send_error(404)
   try:store.delete(m.group(1));return self.reply({'deleted':True})
   except KeyError:return self.reply({'error':'Not found'},404)
  def log_message(self,*a):pass
 return H
def main():
 host=os.environ.get('APP_HOST','127.0.0.1');port=int(os.environ.get('APP_PORT','8000'));s=ThreadingHTTPServer((host,port),handler(NoteStore()))
 print(f'Listening on http://{host}:{port}',flush=True)
 try:s.serve_forever()
 except KeyboardInterrupt:pass
 finally:s.server_close()
if __name__=='__main__':main()
"""
HTML="""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{{NAME}}</title><link rel="stylesheet" href="/style.css"><script defer src="/app.js"></script></head><body><main><header><small>LUMOS STARTER</small><h1>{{NAME}}</h1><p>Private, local-first notes.</p></header><section><h2>Your note</h2><form id="form"><label>Title<input id="title" required maxlength="160"></label><label>Details<textarea id="body" rows="4"></textarea></label><button>Save note</button><button type="button" id="cancel" hidden>Cancel</button><p id="status" role="status"></p></form></section><section><h2>Saved notes</h2><input id="search" placeholder="Search notes"><ul id="notes"></ul><p id="empty">No notes yet.</p></section><footer>Stored locally on this device.</footer></main></body></html>"""
CSS="""*{box-sizing:border-box}body{margin:0;background:#f1f5f9;color:#172033;font:16px/1.5 system-ui}main{width:min(740px,calc(100% - 32px));margin:32px auto}small{color:#2563eb;font-weight:800;letter-spacing:.15em}h1{font-size:clamp(2rem,7vw,3.3rem)}section{background:white;border:1px solid #e2e8f0;border-radius:16px;padding:20px;margin:20px 0}label{display:block;font-weight:650;margin:12px 0}input,textarea{display:block;width:100%;padding:11px;border:1px solid #cbd5e1;border-radius:9px;font:inherit}button{padding:10px 15px;border:0;border-radius:9px;background:#1d4ed8;color:white;font-weight:700;margin:8px 6px 0 0}ul{list-style:none;padding:0}.note{border-top:1px solid #e2e8f0;padding:14px 0}.note p{white-space:pre-wrap}footer,#empty{color:#64748b;text-align:center}"""
JS="""const $=s=>document.querySelector(s);let editing=null,authToken=null;
window.__lumosAuthReady=false;
window.addEventListener('lumos-auth-token',event=>{
 authToken=event.detail;
 refresh().then(()=>{window.__lumosAuthReady=true;}).catch(error=>$('#status').textContent=error.message);
});
async function api(u,o={}){const headers={'Content-Type':'application/json',...(authToken?{Authorization:'Bearer '+authToken}:{}),...(o.headers||{})};let r=await fetch(u,{...o,headers}),d=await r.json();if(!r.ok)throw Error(d.error||'Request failed');return d}
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
async function refresh(){let a=await api('/api/notes?q='+encodeURIComponent($('#search').value));$('#notes').innerHTML=a.map(n=>'<li class="note"><h3>'+esc(n.title)+'</h3><p>'+esc(n.body)+'</p><button data-edit="'+n.id+'">Edit</button><button data-del="'+n.id+'">Delete</button></li>').join('');$('#empty').hidden=!!a.length;$('#status').textContent=''}
function reset(){$('#form').reset();editing=null;$('#cancel').hidden=true}
$('#form').onsubmit=async e=>{e.preventDefault();try{await api(editing?'/api/notes/'+editing:'/api/notes',{method:editing?'PUT':'POST',body:JSON.stringify({title:$('#title').value,body:$('#body').value})});reset();$('#status').textContent='Saved';await refresh()}catch(x){$('#status').textContent=x.message}};
$('#cancel').onclick=reset;$('#search').oninput=()=>refresh().catch(x=>$('#status').textContent=x.message);
$('#notes').onclick=async e=>{try{let a=e.target.closest('[data-edit]'),d=e.target.closest('[data-del]');if(a){let n=(await api('/api/notes')).find(x=>x.id===+a.dataset.edit);editing=n.id;$('#title').value=n.title;$('#body').value=n.body;$('#cancel').hidden=false}else if(d){await api('/api/notes/'+d.dataset.del,{method:'DELETE'});await refresh()}}catch(x){$('#status').textContent=x.message}};if(!(location.hostname==='127.0.0.1'&&location.port==='8765'))refresh().catch(x=>$('#status').textContent=x.message);
"""
def generate(contract,out):
 target=contract["target"]
 goal=contract["brief"]["user_goal"].lower()
 descriptions=" ".join(item["description"].lower() for item in contract["requirements"])
 if "note" not in goal and "note" not in descriptions:
  raise ValueError("This first generator is scoped to local note-taking applications.")
 if target.get("stack","auto") not in ("auto","python-webview"):
  raise ValueError("This generator supports only auto or python-webview stacks.")
 if target.get("backend","python") != "python" or target.get("frontend","html-css-js") not in ("html-css-js","auto"):
  raise ValueError("This generator requires Python logic and an HTML/CSS/JS frontend.")
 if out.exists() and any(out.iterdir()):raise ValueError(f'Output directory is not empty: {out}')
 out.mkdir(parents=True,exist_ok=True);(out/'web').mkdir();(out/'tests').mkdir()
 (out/'app.py').write_text(APP);(out/'web/index.html').write_text(HTML.replace('{{NAME}}',contract['project']['name']));(out/'web/style.css').write_text(CSS);(out/'web/app.js').write_text(JS)
 (out/'project-spec.json').write_text(json.dumps(contract,indent=2,ensure_ascii=False)+'\n')
 report={"status":"partial_scaffold","template":"local-notes-python-web","implemented_capabilities":["local note create/read/update/delete","local text search","SQLite persistence on device","bundled offline HTML/CSS/JavaScript UI"],"deferred_requirements":[]}
 for requirement in contract["requirements"]:
  description=requirement["description"].lower()
  if any(word in description for word in ("photo","image","camera","attachment","attach")):
   report["deferred_requirements"].append({"id":requirement["id"],"reason":"Photo/media picker and attachment storage are not implemented in this vertical slice."})
  elif any(word in description for word in ("note","search","offline","private","local")):
   continue
  else:
   report["deferred_requirements"].append({"id":requirement["id"],"reason":"No matching generator capability is implemented yet."})
 (out/"generation-report.json").write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
 (out/'README.md').write_text('# '+contract['project']['name']+'\n\nRun python app.py and open http://127.0.0.1:8000. Python standard library only; data is stored in data/app.sqlite3. This is a partial runnable source scaffold, not a complete implementation of every brief requirement and not an Android APK. Photo attachment is deferred; see generation-report.json. Android packaging and device validation remain separate gates.\n')
 (out/'tests/test_app.py').write_text("""import json,tempfile,threading,unittest
from http.server import HTTPServer
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from app import NoteStore,handler
class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.store=NoteStore(Path(self.tmp.name)/'db')
  self.server=HTTPServer(('127.0.0.1',0),handler(self.store));self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
  self.base='http://127.0.0.1:'+str(self.server.server_port)
 def tearDown(self):
  self.server.shutdown();self.server.server_close();self.thread.join();self.tmp.cleanup()
 def call(self,path,method='GET',data=None):
  raw=None if data is None else json.dumps(data).encode()
  req=Request(self.base+path,data=raw,method=method,headers={'Content-Type':'application/json'})
  with urlopen(req) as response:return response.status,response.read()
 def test_http_crud_and_frontend(self):
  status,html=self.call('/');self.assertEqual(status,200);self.assertIn(b'<html',html)
  status,body=self.call('/api/notes','POST',{'title':'Trip','body':'North trail'});self.assertEqual(status,201);item=json.loads(body)
  self.assertEqual(json.loads(self.call('/api/notes?q=trail')[1])[0]['id'],item['id'])
  self.call('/api/notes/'+str(item['id']),'PUT',{'title':'Edited','body':'South'})
  self.assertEqual(json.loads(self.call('/api/notes')[1])[0]['title'],'Edited')
  self.call('/api/notes/'+str(item['id']),'DELETE');self.assertEqual(json.loads(self.call('/api/notes')[1]),[])
 def test_store_rejects_blank_title(self):
  with self.assertRaises(ValueError):self.store.save(' ')
if __name__=='__main__':unittest.main()
""")
def main():
 p=argparse.ArgumentParser();p.add_argument('project',type=Path);p.add_argument('--schema',type=Path,default=Path(__file__).resolve().parents[1]/'PROJECT_SPEC.schema.json');p.add_argument('--out',type=Path,required=True);a=p.parse_args()
 c=validate(a.project,a.schema);generate(c,a.out);print('GENERATED '+c['project']['id'])
if __name__=='__main__':main()
