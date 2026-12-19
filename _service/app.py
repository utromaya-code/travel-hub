"""Private club inbox. Run with a single Uvicorn process behind the HTTPS proxy."""
import asyncio, json, os, re, secrets, sqlite3, time
from contextlib import asynccontextmanager, contextmanager, closing
from datetime import datetime, timezone, timedelta
from html import escape
from pathlib import Path
from urllib.request import Request as URLRequest, urlopen
from uuid import UUID

from fastapi import FastAPI, Request, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, StrictBool

ROOT = 'https://leads.shunyata-club.ru'
TOURS = {
    'club': ('Подбор поездки','https://shunyata-club.ru'),
    'kanchenjunga': ('Канченджанга','https://kanchenjunga.ru'),
    'tibet': ('Тибет','https://tibet2027.ru'),
    'cambodia': ('Камбоджа','https://cambodiamoto.ru'),
    'kohrong': ('Ко Ронг','https://cambodiamoto.ru'),
    'china': ('Китай','https://shangrila-trip.ru')
}
MODES={'motorcycle':'мотоцикл','road':'микроавтобус','retreat':'только ретрит','unsure':'ещё выбирает','':''}
ISLAND={'yes':'интересен','no':'без ретрита','unsure':'пока не решил','':''}
DB = Path(os.environ.get('CLUB_DB','/data/leads.sqlite3'))
PASS=os.environ.get('CLUB_PASSWORD','')
TOKEN=os.environ.get('CLUB_BOT_TOKEN','')
CHAT=os.environ.get('CLUB_CHAT_ID','')
DAYS=90
auth=HTTPBasic()
os.umask(0o077)

@contextmanager
def db():
    with closing(sqlite3.connect(DB,timeout=5)) as c:
        c.row_factory=sqlite3.Row
        c.execute('PRAGMA secure_delete=ON')
        with c: yield c

def init():
    if len(PASS)<24 or not re.fullmatch(r'[0-9]+:[a-zA-Z0-9_-]{20,}', TOKEN) or not re.fullmatch(r'[1-9][0-9]{2,19}', CHAT):
        raise RuntimeError('Configure a private Telegram chat, bot and strong admin password')
    if Path(__file__).resolve().parent in DB.resolve().parents:
        raise RuntimeError('Keep the database outside the source directory')
    DB.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with db() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS leads(
          id INTEGER PRIMARY KEY AUTOINCREMENT, handle TEXT UNIQUE NOT NULL, created INTEGER NOT NULL,
          trip TEXT NOT NULL, payload TEXT NOT NULL, stage TEXT NOT NULL DEFAULT 'new',
          sent INTEGER, attempts INTEGER NOT NULL DEFAULT 0, retry INTEGER NOT NULL DEFAULT 0);
          CREATE INDEX IF NOT EXISTS delivery ON leads(sent,retry);
          CREATE TABLE IF NOT EXISTS throttle(bucket INTEGER, client TEXT, total INTEGER, PRIMARY KEY(bucket,client));''')

def deliver(row):
    # The Telegram message never contains a name, phone, message or an access token.
    msg=f'Новая заявка №{row["id"]} · {TOURS[row["trip"]][0]}\n{ROOT}/inbox/{row["id"]}'
    data=json.dumps(dict(chat_id=CHAT,text=msg,link_preview_options={'is_disabled': True})).encode()
    req=URLRequest('https://api.telegram.org/bot'+TOKEN+'/sendMessage',data,{'Content-Type':'application/json'})
    with urlopen(req, timeout=9) as res:
        result=json.load(res)
        return bool(result.get('ok') and str(result.get('result',{}).get('chat',{}).get('id'))==CHAT)

def process():
    now=int(time.time())
    with db() as c:
        c.execute('DELETE FROM leads WHERE created<?',(now-DAYS*86400,))
        c.execute('DELETE FROM throttle WHERE bucket<?',(now//600-1,))
        row=c.execute('SELECT id,trip,attempts FROM leads WHERE sent IS NULL AND retry<=? ORDER BY retry,id LIMIT 1',(now,)).fetchone()
        if not row:return False
        c.execute('UPDATE leads SET retry=?, attempts=attempts+1 WHERE id=?',(now+90,row['id']))
    try: ok=deliver(row)
    except Exception: ok=False
    with db() as c:
        delay=min(3600,15*2**min(9,row['attempts']))
        c.execute('UPDATE leads SET sent=?,retry=? WHERE id=?',(now if ok else None,now+delay,row['id']))
    return True

async def worker():
    while True:
        try:busy=await asyncio.to_thread(process)
        except Exception:busy=False
        await asyncio.sleep(1.1 if busy else 4)

@asynccontextmanager
async def lifespan(app):
    init()
    task=asyncio.create_task(worker())
    try:yield
    finally:
        task.cancel()
        await asyncio.gather(task,return_exceptions=True)

app=FastAPI(lifespan=lifespan,docs_url=None,redoc_url=None,openapi_url=None)
app.add_middleware(CORSMiddleware,allow_origins=sorted({x[1] for x in TOURS.values()}),allow_methods=['POST'],allow_headers=['Content-Type'],allow_credentials=False)

class Lead(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
    handle:UUID
    trip:str=Field(max_length=32)
    name:str=Field(min_length=1,max_length=90)
    contact:str=Field(min_length=3,max_length=100)
    email:str=Field(default='',max_length=150)
    comment:str=Field(default='',max_length=1200)
    mode:str=''
    island:str=''
    consent:StrictBool
    source:str=Field(default='',max_length=120)
    tags:dict[str,str]=Field(default_factory=dict,max_length=4)

    @field_validator('tags')
    @classmethod
    def check_tags(cls,d):
        for k,v in d.items():
            if k not in ('utm_source','utm_campaign','utm_medium','utm_content') or not re.fullmatch(r'[\w. -]{1,80}',v):
                raise ValueError('Bad source')
        return d

def save(lead,client):
    now=int(time.time())
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        if c.execute('SELECT 1 FROM leads WHERE handle=?',(str(lead.handle),)).fetchone():return True
        c.execute('INSERT INTO throttle VALUES(?,?,1) ON CONFLICT(bucket,client) DO UPDATE SET total=total+1',(now//600,client))
        if c.execute('SELECT total FROM throttle WHERE bucket=? AND client=?',(now//600,client)).fetchone()[0]>12:
            return False
        c.execute('INSERT INTO leads(handle,created,trip,payload) VALUES(?,?,?,?)',(str(lead.handle),now,lead.trip,lead.model_dump_json(exclude={'handle','trip'})))
    return True

@app.post('/v1/leads')
async def collect(request:Request):
    if request.headers.get('content-type','').split(';')[0]!='application/json':
        raise HTTPException(415)
    buf=bytearray()
    async for chunk in request.stream():
        if len(buf)+len(chunk)>12288:raise HTTPException(413)
        buf.extend(chunk)
    try: lead=Lead.model_validate_json(buf)
    except ValidationError:raise HTTPException(422,'Invalid form') from None
    if lead.trip not in TOURS or request.headers.get('origin')!=TOURS[lead.trip][1]:
        raise HTTPException(403)
    if not lead.consent or lead.mode not in MODES or lead.island not in ISLAND or lead.handle.version!=4:
        raise HTTPException(422,'Invalid confirmation')
    if lead.email and not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',lead.email):
        raise HTTPException(422,'Invalid email')
    if not re.fullmatch(r'[a-zA-Z0-9.:-]*',lead.source):raise HTTPException(422,'Invalid source')
    # The reverse proxy overwrites this header. Short-lived rate limits are separate from leads.
    client=request.headers.get('x-real-ip') or (request.client.host if request.client else 'unknown')
    if not await asyncio.to_thread(save,lead,client):raise HTTPException(429)
    return JSONResponse({'saved':True},status_code=201,headers={'Cache-Control':'no-store'})

def private(user:HTTPBasicCredentials=Depends(auth)):
    if not (secrets.compare_digest(user.username.encode(),b'club') and secrets.compare_digest(user.password.encode(),PASS.encode())):
        raise HTTPException(401,headers={'WWW-Authenticate':'Basic realm="Club"'})

PROTECT=[Depends(private)]
def page(content):
    h='''<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Шуньята · Заявки</title><style>body{margin:2rem auto;padding:0 18px;font:17px/1.5 system-ui;max-width:740px;background:#faf7f0;color:#28231f}h1,h2{font:normal 2.2rem Georgia}h2{font-size:1.55rem;margin:0}article{padding:1.3rem 0;border-top:1px solid #c5bfb3}small{color:#655e54}a{color:#813529}p{overflow-wrap:anywhere;white-space:pre-wrap}button{padding:.75rem;margin:.5rem .4rem 0 0;background:#833a2e;color:white;font:inherit;border:0;cursor:pointer}form{display:inline}</style>
<a href="/inbox">Все заявки</a> · <a href="/inbox?stage=new">Новые</a> · <a href="/inbox?stage=contacted">В работе</a><h1>Шуньята</h1>'''
    return HTMLResponse(h+content+'</html>',headers={'Cache-Control':'private, no-store','Referrer-Policy':'no-referrer','X-Robots-Tag':'noindex','Content-Security-Policy':"default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'"})

@app.get('/inbox',dependencies=PROTECT)
def list_leads(stage:str='',before:int=9223372036854775807):
    with db() as c:
        rows=c.execute("SELECT id,created,trip,stage,sent FROM leads WHERE id<? AND (?='' OR stage=?) ORDER BY id DESC LIMIT 51",(before,stage,stage)).fetchall()
    result=''
    for r in rows[:50]:
        title=TOURS[r['trip']][0]
        when=datetime.fromtimestamp(r['created'],tz=timezone(timedelta(hours=3))).strftime('%d.%m.%Y %H:%M МСК')
        state='Новая' if r['stage']=='new' else 'В работе'
        notice='Уведомление отправлено' if r['sent'] else 'Уведомление в очереди'
        result+=f'<article><h2><a href="/inbox/{r["id"]}">№{r["id"]} · {title}</a></h2><small>{when} · {state} · {notice}</small></article>'
    if len(rows)>50:result+=f'<a href="/inbox?before={rows[49]["id"]}&amp;stage={escape(stage)}">Более ранние</a>'
    return page(result or '<p>Заявок пока нет.</p>')

@app.get('/inbox/{number}',dependencies=PROTECT)
def show(number:int):
    with db() as c:r=c.execute('SELECT * FROM leads WHERE id=?',(number,)).fetchone()
    if not r:raise HTTPException(404)
    x=json.loads(r['payload'])
    title=TOURS[r['trip']][0]
    h=f'<h2>№{number} · {title}</h2>'
    for key,label in [('name','Участник'),('contact','Связь'),('email','Почта'),('comment','Комментарий'),('source','Источник')]:
        if x[key]:h+=f'<p><small>{label}</small><br>{escape(x[key])}</p>'
    if x['mode']:h+=f'<p>Формат · {MODES[x["mode"]]}</p>'
    if x['island'] and r['trip']=='cambodia':h+=f'<p>Остров · {ISLAND[x["island"]]}</p>'
    for k,v in x['tags'].items():h+=f'<p>{escape(k)} · {escape(v)}</p>'
    return page(h+f'<form action="/inbox/{number}/contacted" method="post"><button>В работе</button></form><details><summary>Завершить переписку</summary><form action="/inbox/{number}/delete" method="post"><button>Удалить заявку безвозвратно</button></form></details>')

@app.post('/inbox/{number}/{action}',dependencies=PROTECT)
def update(request:Request,number:int,action:str):
    if request.headers.get('origin')!=ROOT:raise HTTPException(403)
    with db() as c:
        if action=='contacted':c.execute("UPDATE leads SET stage='contacted' WHERE id=?",(number,))
        elif action=='delete':c.execute("DELETE FROM leads WHERE id=?",(number,))
        else:raise HTTPException(404)
    return RedirectResponse('/inbox',status_code=303)
