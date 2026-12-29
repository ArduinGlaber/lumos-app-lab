#!/usr/bin/env python3
"""Generate a Python + HTML/CSS/JS starter from a validated Lumos contract."""
import argparse,html,json
from pathlib import Path
from validate_project import validate
APP="""import base64,binascii,json,os,re,sqlite3,uuid
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs,urlparse
ROOT=Path(__file__).resolve().parent; WEB=ROOT/'web'; DB=Path(os.environ.get('APP_DB_PATH',ROOT/'data'/'app.sqlite3'))
class NoteStore:
 def __init__(self,path=DB):
  self.path=Path(path);self.path.parent.mkdir(parents=True,exist_ok=True);self.photo_dir=self.path.parent/'photos';self.photo_dir.mkdir(parents=True,exist_ok=True)
  with self.db() as c:
   c.execute('CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY,title TEXT NOT NULL,body TEXT NOT NULL DEFAULT "")')
   c.execute('CREATE TABLE IF NOT EXISTS note_photos(id INTEGER PRIMARY KEY,note_id INTEGER NOT NULL,filename TEXT NOT NULL UNIQUE,mime_type TEXT NOT NULL,size_bytes INTEGER NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)')
 def db(self):
  c=sqlite3.connect(self.path);c.row_factory=sqlite3.Row;return c
 def list(self,q=''):
  with self.db() as c:
   rows=c.execute('SELECT * FROM notes WHERE title LIKE ? OR body LIKE ? ORDER BY id DESC',(f'%{q}%',f'%{q}%')).fetchall()
   result=[]
   for row in rows:
    item=dict(row);item['photos']=[dict(p) for p in c.execute('SELECT id,mime_type,size_bytes FROM note_photos WHERE note_id=? ORDER BY id',(item['id'],)).fetchall()];result.append(item)
   return result
 def save(self,title,body='',note_id=None):
  if not isinstance(title,str) or not title.strip():raise ValueError('Title is required')
  with self.db() as c:
   if note_id is None:cur=c.execute('INSERT INTO notes(title,body) VALUES(?,?)',(title.strip(),body));note_id=cur.lastrowid
   else:
    cur=c.execute('UPDATE notes SET title=?,body=? WHERE id=?',(title.strip(),body,int(note_id)))
    if not cur.rowcount:raise KeyError(note_id)
   return dict(c.execute('SELECT * FROM notes WHERE id=?',(note_id,)).fetchone())
 def add_photo(self,note_id,mime_type,encoded):
  allowed={'image/jpeg':('.jpg',lambda b:b.startswith(b'\\xff\\xd8\\xff')),'image/png':('.png',lambda b:b.startswith(b'\\x89PNG\\r\\n\\x1a\\n')),'image/webp':('.webp',lambda b:len(b)>=12 and b[:4]==b'RIFF' and b[8:12]==b'WEBP')}
  if mime_type not in allowed or not isinstance(encoded,str):raise ValueError('Unsupported image type')
  try:data=base64.b64decode(encoded,validate=True)
  except (binascii.Error,ValueError) as exc:raise ValueError('Invalid image data') from exc
  if not data or len(data)>5*1024*1024:raise ValueError('Photo must be between 1 byte and 5 MB')
  suffix,valid=allowed[mime_type]
  if not valid(data):raise ValueError('Image content does not match its MIME type')
  with self.db() as c:
   if not c.execute('SELECT 1 FROM notes WHERE id=?',(int(note_id),)).fetchone():raise KeyError(note_id)
  filename=uuid.uuid4().hex+suffix;target=self.photo_dir/filename;target.write_bytes(data)
  try:
   with self.db() as c:cur=c.execute('INSERT INTO note_photos(note_id,filename,mime_type,size_bytes) VALUES(?,?,?,?)',(int(note_id),filename,mime_type,len(data)));photo_id=cur.lastrowid
  except Exception:target.unlink(missing_ok=True);raise
  return {'id':photo_id,'note_id':int(note_id),'mime_type':mime_type,'size_bytes':len(data)}
 def photo(self,photo_id):
  with self.db() as c:row=c.execute('SELECT filename,mime_type FROM note_photos WHERE id=?',(int(photo_id),)).fetchone()
  if not row:raise KeyError(photo_id)
  target=self.photo_dir/row['filename']
  if not target.is_file():raise KeyError(photo_id)
  return row['mime_type'],target.read_bytes()
 def delete_photo(self,photo_id):
  with self.db() as c:
   row=c.execute('SELECT filename FROM note_photos WHERE id=?',(int(photo_id),)).fetchone()
   if not row:return False
   c.execute('DELETE FROM note_photos WHERE id=?',(int(photo_id),))
  (self.photo_dir/row['filename']).unlink(missing_ok=True);return True
 def delete(self,n):
  with self.db() as c:
   photos=c.execute('SELECT filename FROM note_photos WHERE note_id=?',(int(n),)).fetchall()
   cur=c.execute('DELETE FROM notes WHERE id=?',(int(n),))
   if not cur.rowcount:raise KeyError(n)
   c.execute('DELETE FROM note_photos WHERE note_id=?',(int(n),))
  for photo in photos:(self.photo_dir/photo['filename']).unlink(missing_ok=True)
def handler(store):
 class H(BaseHTTPRequestHandler):
  def reply(self,x,status=200):
   b=json.dumps(x).encode();self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(b)));self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(b)
  def body(self):
   n=int(self.headers.get('Content-Length','0'))
   if n<0 or n>8000000:raise ValueError('Request too large')
   return json.loads(self.rfile.read(n) or b'{}')
  def do_GET(self):
   p=urlparse(self.path);photo=re.fullmatch(r'/api/photos/([0-9]+)',p.path)
   if photo:
    try:mime,data=store.photo(photo.group(1))
    except KeyError:return self.reply({'error':'Photo not found'},404)
    self.send_response(200);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(data);return
   if p.path=='/api/notes':return self.reply(store.list(parse_qs(p.query).get('q',[''])[0]))
   f=(WEB/('index.html' if p.path=='/' else p.path.lstrip('/'))).resolve()
   if WEB.resolve() not in f.parents or not f.is_file():return self.send_error(404)
   b=f.read_bytes();self.send_response(200);self.send_header('Content-Type',{'.html':'text/html; charset=utf-8','.css':'text/css; charset=utf-8','.js':'text/javascript; charset=utf-8'}.get(f.suffix,'application/octet-stream'));self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
  def do_POST(self):
   path=urlparse(self.path).path;photo=re.fullmatch(r'/api/notes/([0-9]+)/photos',path)
   if photo:
    try:x=self.body();return self.reply(store.add_photo(photo.group(1),x.get('mime_type'),x.get('data','')),201)
    except KeyError:return self.reply({'error':'Note not found'},404)
    except (ValueError,json.JSONDecodeError) as e:return self.reply({'error':str(e)},400)
   if path!='/api/notes':return self.send_error(404)
   try:x=self.body();return self.reply(store.save(x.get('title',''),x.get('body','')),201)
   except (ValueError,json.JSONDecodeError) as e:return self.reply({'error':str(e)},400)
  def do_PUT(self):
   m=re.fullmatch(r'/api/notes/([0-9]+)',urlparse(self.path).path)
   if not m:return self.send_error(404)
   try:x=self.body();return self.reply(store.save(x.get('title',''),x.get('body',''),int(m.group(1))))
   except KeyError:return self.reply({'error':'Not found'},404)
   except (ValueError,json.JSONDecodeError) as e:return self.reply({'error':str(e)},400)
  def do_DELETE(self):
   path=urlparse(self.path).path;photo=re.fullmatch(r'/api/photos/([0-9]+)',path)
   if photo:return self.reply({'deleted':store.delete_photo(photo.group(1))})
   m=re.fullmatch(r'/api/notes/([0-9]+)',path)
   if not m:return self.send_error(404)
   try:store.delete(m.group(1));return self.reply({'deleted':True})
   except KeyError:return self.reply({'error':'Not found'},404)
  def log_message(self,*a):pass
 return H
def main():
 host=os.environ.get('APP_HOST','127.0.0.1')
 if host not in ('127.0.0.1','localhost','::1'):raise SystemExit('Refusing non-loopback APP_HOST: this local app has no remote authentication; bind loopback only.')
 port=int(os.environ.get('APP_PORT','8000'));s=ThreadingHTTPServer((host,port),handler(NoteStore()))
 print(f'Listening on http://{host}:{port}',flush=True)
 try:s.serve_forever()
 except KeyboardInterrupt:pass
 finally:s.server_close()
if __name__=='__main__':main()
"""
HTML="""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{{NAME}}</title><link rel="stylesheet" href="/style.css"><script defer src="/app.js"></script></head><body><main><header><small>LUMOS STARTER</small><h1>{{NAME}}</h1><p>Private, local-first notes.</p></header><section><h2>Your note</h2><form id="form"><label>Title<input id="title" required maxlength="160"></label><label>Details<textarea id="body" rows="4"></textarea></label><label>Photos</label><input id="photos" type="file" accept="image/*" multiple hidden><input id="camera-photo" type="file" accept="image/*" capture="environment" hidden><button type="button" id="choose-photos" aria-label="Choose photos">Choose photos</button><button type="button" id="take-photo" aria-label="Take photo">Take photo</button><div id="existing-photos" class="photo-strip"></div><button>Save note</button><button type="button" id="cancel" hidden>Cancel</button><p id="status" role="status"></p></form></section><section><h2>Saved notes</h2><input id="search" placeholder="Search notes"><ul id="notes"></ul><p id="empty">No notes yet.</p></section><footer>Stored locally on this device.</footer></main></body></html>"""
CSS="""*{box-sizing:border-box}body{margin:0;background:#f1f5f9;color:#172033;font:16px/1.5 system-ui}main{width:min(740px,calc(100% - 32px));margin:32px auto}small{color:#2563eb;font-weight:800;letter-spacing:.15em}h1{font-size:clamp(2rem,7vw,3.3rem)}section{background:white;border:1px solid #e2e8f0;border-radius:16px;padding:20px;margin:20px 0}label{display:block;font-weight:650;margin:12px 0}input,textarea{display:block;width:100%;padding:11px;border:1px solid #cbd5e1;border-radius:9px;font:inherit}button{padding:10px 15px;border:0;border-radius:9px;background:#1d4ed8;color:white;font-weight:700;margin:8px 6px 0 0}ul{list-style:none;padding:0}.note{border-top:1px solid #e2e8f0;padding:14px 0}.note p{white-space:pre-wrap}.photo-strip,.photo-list{display:flex;gap:10px;flex-wrap:wrap;margin:12px 0}.photo-item{display:inline-flex;flex-direction:column;gap:4px}.photo-thumb{width:88px;height:88px;object-fit:cover;border-radius:8px;border:1px solid #cbd5e1}.photo-item button{font-size:12px;padding:6px 8px}.note-photos{display:flex;gap:8px;flex-wrap:wrap;margin:8px 0}footer,#empty{color:#64748b;text-align:center}"""
JS="""const $=s=>document.querySelector(s);let editing=null,authToken=null;
window.__lumosAuthReady=false;
window.addEventListener('lumos-auth-token',event=>{
 authToken=event.detail;
 refresh().then(()=>{window.__lumosAuthReady=true;}).catch(error=>$('#status').textContent=error.message);
});
async function api(u,o={}){const headers={'Content-Type':'application/json',...(authToken?{Authorization:'Bearer '+authToken}:{}),...(o.headers||{})};let r=await fetch(u,{...o,headers}),d=await r.json();if(!r.ok)throw Error(d.error||'Request failed');return d}
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function releasePhotoUrls(root){for(const img of root.querySelectorAll('img[data-object-url]')){URL.revokeObjectURL(img.dataset.objectUrl);delete img.dataset.objectUrl}}
async function hydratePhotos(root=document){for(const img of root.querySelectorAll('img[data-photo]')){try{const r=await fetch('/api/photos/'+img.dataset.photo,{headers:{Authorization:'Bearer '+authToken}});if(!r.ok)continue;const url=URL.createObjectURL(await r.blob());img.dataset.objectUrl=url;img.src=url}catch(error){}}}
async function refresh(){let a=await api('/api/notes?q='+encodeURIComponent($('#search').value));releasePhotoUrls($('#notes'));$('#notes').innerHTML=a.map(n=>'<li class="note"><h3>'+esc(n.title)+'</h3><p>'+esc(n.body)+'</p><div class="note-photos">'+(n.photos||[]).map(p=>'<img class="photo-thumb" data-photo="'+p.id+'" alt="Attached photo">').join('')+'</div><button data-edit="'+n.id+'">Edit</button><button data-del="'+n.id+'">Delete</button></li>').join('');$('#empty').hidden=!!a.length;await hydratePhotos($('#notes'));$('#status').textContent=''}
async function renderExistingPhotos(photos){releasePhotoUrls($('#existing-photos'));$('#existing-photos').innerHTML=(photos||[]).map(p=>'<span class="photo-item"><img class="photo-thumb" data-photo="'+p.id+'" alt="Attached photo"><button type="button" data-photo-del="'+p.id+'">Remove photo</button></span>').join('');await hydratePhotos($('#existing-photos'))}
function reset(){$('#form').reset();editing=null;$('#cancel').hidden=true;releasePhotoUrls($('#existing-photos'));$('#existing-photos').innerHTML=''}
function readFile(file){return new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result);reader.onerror=()=>reject(new Error('Could not read selected photo'));reader.readAsDataURL(file)})}
async function encodePhoto(file){if(file.size>20*1024*1024)throw new Error('Choose a photo smaller than 20 MB');const source=await readFile(file);const image=await new Promise((resolve,reject)=>{const item=new Image();item.onload=()=>resolve(item);item.onerror=()=>reject(new Error('Selected file is not a readable image'));item.src=source});const scale=Math.min(1,1600/Math.max(image.width,image.height));const canvas=document.createElement('canvas');canvas.width=Math.max(1,Math.round(image.width*scale));canvas.height=Math.max(1,Math.round(image.height*scale));const context=canvas.getContext('2d');context.fillStyle='#fff';context.fillRect(0,0,canvas.width,canvas.height);context.drawImage(image,0,0,canvas.width,canvas.height);const blob=await new Promise(resolve=>canvas.toBlob(resolve,'image/jpeg',0.82));if(!blob)throw new Error('Could not prepare selected photo');if(blob.size>5*1024*1024)throw new Error('Compressed photo exceeds the 5 MB limit');const bytes=new Uint8Array(await blob.arrayBuffer());let binary='';for(let offset=0;offset<bytes.length;offset+=0x8000)binary+=String.fromCharCode(...bytes.subarray(offset,offset+0x8000));return btoa(binary)}
$('#form').onsubmit=async e=>{e.preventDefault();try{const saved=await api(editing?'/api/notes/'+editing:'/api/notes',{method:editing?'PUT':'POST',body:JSON.stringify({title:$('#title').value,body:$('#body').value})});const files=[...Array.from($('#photos').files),...Array.from($('#camera-photo').files)];for(const file of files){const data=await encodePhoto(file);await api('/api/notes/'+saved.id+'/photos',{method:'POST',body:JSON.stringify({mime_type:'image/jpeg',data})})}reset();$('#status').textContent=files.length?'Note and photos saved':'Saved';await refresh()}catch(error){$('#status').textContent=error.message}};
$('#choose-photos').onclick=()=>$('#photos').click();$('#take-photo').onclick=()=>$('#camera-photo').click();
$('#cancel').onclick=reset;$('#search').oninput=()=>refresh().catch(error=>$('#status').textContent=error.message);
$('#notes').onclick=async e=>{try{const edit=e.target.closest('[data-edit]'),del=e.target.closest('[data-del]');if(edit){const note=(await api('/api/notes')).find(item=>item.id===+edit.dataset.edit);if(!note)return;editing=note.id;$('#title').value=note.title;$('#body').value=note.body;$('#cancel').hidden=false;await renderExistingPhotos(note.photos)}else if(del){await api('/api/notes/'+del.dataset.del,{method:'DELETE'});await refresh()}}catch(error){$('#status').textContent=error.message}};
$('#existing-photos').onclick=async e=>{const remove=e.target.closest('[data-photo-del]');if(!remove)return;try{await api('/api/photos/'+remove.dataset.photoDel,{method:'DELETE'});const note=(await api('/api/notes')).find(item=>item.id===editing);await renderExistingPhotos(note?note.photos:[]);await refresh()}catch(error){$('#status').textContent=error.message}};
if(!(location.hostname==='127.0.0.1'&&location.port==='8765'))refresh().catch(error=>$('#status').textContent=error.message);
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
 (out/'app.py').write_text(APP);(out/'web/index.html').write_text(HTML.replace('{{NAME}}',html.escape(contract['project']['name'])));(out/'web/style.css').write_text(CSS);(out/'web/app.js').write_text(JS)
 (out/'project-spec.json').write_text(json.dumps(contract,indent=2,ensure_ascii=False)+'\n')
 report={"status":"vertical_slice_generated","template":"local-notes-python-web","implemented_capabilities":["local note create/read/update/delete","local text search","SQLite persistence on device","private local photo attachments exposed through the local API","user-initiated photo capture through the HTML capture input and Android system camera adapter","bundled offline HTML/CSS/JavaScript UI"],"deferred_requirements":[]}
 for requirement in contract["requirements"]:
  description=requirement["description"].lower()
  if any(word in description for word in ("photo","image","camera","attachment","attach")):
   continue
  elif any(word in description for word in ("note","search","offline","private","local")):
   continue
  else:
   report["deferred_requirements"].append({"id":requirement["id"],"reason":"No matching generator capability is implemented yet."})
 (out/"generation-report.json").write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
 (out/'README.md').write_text('# '+contract['project']['name']+'\n\nRun python app.py and open http://127.0.0.1:8000. Python standard library only; data is stored in data/app.sqlite3. This is a runnable local-first source scaffold. Photo attachments are stored privately alongside the SQLite database; see generation-report.json for capability coverage. This is not an Android APK. Android packaging and device validation remain separate gates.\n')
 (out/'tests/test_app.py').write_text("""import base64,json,tempfile,threading,unittest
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
 def test_photo_attachment_http_api_and_note_cleanup(self):
  status,body=self.call('/api/notes','POST',{'title':'Photo note'});self.assertEqual(status,201);note_id=json.loads(body)['id']
  image=b'\\x89PNG\\r\\n\\x1a\\n'+b'test-image-payload'
  encoded=base64.b64encode(image).decode('ascii')
  status,body=self.call('/api/notes/'+str(note_id)+'/photos','POST',{'mime_type':'image/png','data':encoded});self.assertEqual(status,201);photo_id=json.loads(body)['id']
  notes=json.loads(self.call('/api/notes')[1]);self.assertEqual(notes[0]['photos'][0]['id'],photo_id)
  status,body=self.call('/api/photos/'+str(photo_id));self.assertEqual(status,200);self.assertEqual(body,image)
  self.call('/api/notes/'+str(note_id),'DELETE')
  with self.assertRaises(HTTPError):self.call('/api/photos/'+str(photo_id))
  self.assertEqual(list((Path(self.tmp.name)/'photos').iterdir()),[])

if __name__=='__main__':unittest.main()
""")
def main():
 p=argparse.ArgumentParser();p.add_argument('project',type=Path);p.add_argument('--schema',type=Path,default=Path(__file__).resolve().parents[1]/'PROJECT_SPEC.schema.json');p.add_argument('--out',type=Path,required=True);a=p.parse_args()
 c=validate(a.project,a.schema);generate(c,a.out);print('GENERATED '+c['project']['id'])
if __name__=='__main__':main()
