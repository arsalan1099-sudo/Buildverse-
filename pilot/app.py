"""Buildverse invitation-only pilot. No contracts or payments."""
import os, re, hashlib, logging
from html import escape as esc
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from http.cookies import SimpleCookie
from urllib.parse import parse_qs
import psycopg
from psycopg.rows import dict_row

CITIES={'IN':['Malegaon','Nashik','Pune','Mumbai'],'SA':['Jeddah','Makkah','Madinah','Riyadh']}
CASH={'IN':'INR','SA':'SAR'}
STYLE="""*{box-sizing:border-box}body{margin:auto;max-width:900px;padding:20px;background:#f6f4ef;color:#143b39;font:16px/1.5 system-ui;overflow-wrap:anywhere}header,section{background:#103937;color:white;border-radius:18px;padding:24px;margin:12px 0}section{background:white;color:inherit;border:1px solid #dde3df}b{color:#ffbc88}h1,h2{font:normal 30px Georgia;margin:12px 0}h2{font-size:24px}input,textarea,select,button{display:block;width:100%;font:inherit;color:inherit;padding:11px;border:1px solid #b6c5bf;border-radius:10px;background:white;margin:5px 0 16px}button{background:#ffbc88;color:#103937;border:none;font-weight:bold;cursor:pointer}summary{cursor:pointer;font-weight:bold}small{color:#536b67}p{white-space:pre-wrap}a{color:inherit}article{border-top:1px solid #d6ded7;padding-top:14px;margin:14px 0}header button{width:auto;margin:10px 0 0;padding:6px 12px}"""
def field(name,label,typ='text',limit=100):
    limits=f'min="1" max="{limit}"' if typ=='number' else f'maxlength="{limit}"'
    return f'<label>{label}<input required type="{typ}" name="{name}" {limits}></label>'
def form(route,fields,button):
    return f'<form method="post" action="/{route}">{fields}<button>{button}</button></form>'
def text(d,k,n):
    v=d[k].strip()
    if not 0<len(v)<=n or chr(0) in v:raise ValueError()
    return v
def num(d,k,limit=999999999999):
    v=int(d[k])
    if not 0<v<=limit:raise ValueError()
    return v
def member(db,key):
    if not re.fullmatch('[a-f0-9]{32}',key):return None
    return db.execute('SELECT id,kind,market,label FROM members WHERE enabled AND digest=%s',(hashlib.sha256(key.encode()).hexdigest(),)).fetchone()
def update(db,u,path,d):
    uid=u['id']
    if path=='/project' and u['kind']=='client':
        if d['city'] not in CITIES[u['market']]:raise ValueError()
        db.execute('INSERT INTO projects(owner_id,city,title,scope,budget) VALUES(%s,%s,%s,%s,%s)',(uid,d['city'],text(d,'title',100),text(d,'scope',1500),num(d,'budget')))
    elif path=='/quote' and u['kind']=='professional':
        p=db.execute('SELECT p.id FROM projects p JOIN members m ON p.owner_id=m.id WHERE p.id=%s AND m.market=%s AND p.preferred IS NULL AND m.enabled FOR UPDATE OF p',(num(d,'project'),u['market'])).fetchone()
        if not p:raise ValueError()
        db.execute('INSERT INTO bids(project_id,pro,fee,days,note) VALUES(%s,%s,%s,%s,%s)',(p['id'],uid,num(d,'fee'),num(d,'days',3650),text(d,'note',1000)))
    elif path=='/prefer' and u['kind']=='client' and d.get('approve')=='yes':
        if not db.execute('UPDATE projects p SET preferred=b.id FROM bids b WHERE p.id=b.project_id AND p.owner_id=%s AND b.id=%s AND p.preferred IS NULL',(uid,num(d,'bid'))).rowcount:raise ValueError()
    else:raise ValueError()
def board(db,u):
    client=u['kind']=='client'
    country=u['market']
    cash=CASH[country]
    out='<header><b>Buildverse / '+country+'</b><h1>'+('My projects' if client else 'Available projects')+'</h1>'+esc(u['label'])+' · '+cash+' · <a href="/">Refresh</a>'+form('logout','','Sign out')+'</header>'
    if client:
        choices=''.join(f'<option>{c}</option>' for c in CITIES[country])
        out+='<section><details open><summary>New project</summary>'+form('project',field('title','Project title')+'<label>City<select name="city">'+choices+'</select></label>'+field('budget','Budget in '+cash,'number',999999999999)+'<label>Scope<textarea required name="scope" maxlength="1500"></textarea></label>','Post to this pilot market')+'</details></section>'
    rows=db.execute('SELECT p.* FROM projects p JOIN members m ON m.id=p.owner_id WHERE m.market=%s AND m.enabled AND (%s OR m.id=%s) ORDER BY p.id DESC LIMIT 100',(country,not client,u['id'])).fetchall()
    if not rows:out+='<section>No projects in this workspace yet.</section>'
    for p in rows:
        pid=p['id']
        out+=f"""<section><small>#{pid} · {esc(p['city'])} · {cash} {p['budget']:,}</small><h2 dir="auto">{esc(p['title'])}</h2><p dir="auto">{esc(p['scope'])}</p>"""
        bids=db.execute('SELECT b.*,m.label FROM bids b JOIN members m ON b.pro=m.id WHERE b.project_id=%s AND (%s OR b.pro=%s) ORDER BY fee',(pid,client,u['id'])).fetchall()
        for b in bids:
            out+=f"""<article>{esc(b['label'])} · {cash} {b['fee']:,} · {b['days']} days<p dir="auto">{esc(b['note'])}</p>"""
            if p['preferred']==b['id']:out+='<strong>Preferred quote</strong>'
            elif client and not p['preferred']:
                out+=form('prefer',f"""<input type="hidden" name="bid" value="{b['id']}"><label><input type="checkbox" style="display:inline;width:auto" required name="approve" value="yes"> I reviewed this quote. Close bidding for this project.</label>""",'Confirm preference')
            out+='</article>'
        if p['preferred']:out+='<small>Bidding closed. No contract or payment created.</small>'
        elif not client and not bids:
            out+=form('quote',f'<input type="hidden" name="project" value="{pid}">'+field('fee','Fee in '+cash,'number',999999999999)+field('days','Days','number',3650)+'<label>Deliverables<textarea name="note" required maxlength="1000"></textarea></label>','Submit one final quote')
        elif client and not bids:out+='<small>Waiting for quotes</small>'
        out+='</section>'
    return out
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def reply(self,s,status=200,cookie=None):
        body=('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Buildverse | Pilot</title><style>'+STYLE+'</style><body>'+s+'<small>Private pilot · Test data only · Singapore database · No payments</small></body></html>').encode()
        self.send_response(status)
        self.send_header('Content-Type','text/html; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.send_header('X-Robots-Tag','noindex, nofollow')
        if cookie is not None:self.send_header('Set-Cookie','__Host-bv='+cookie+'; Secure; HttpOnly; SameSite=Strict; Path=/; Max-Age='+('28800' if cookie else '0'))
        if status==303:self.send_header('Location','/')
        self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
    def do_GET(self):
        post=self.command=='POST'
        try:
            if self.path=='/healthz' and not post:return self.reply('OK')
            if post:
                if self.headers.get('Origin')!='https://'+self.headers.get('Host','') or self.headers.get_content_type()!='application/x-www-form-urlencoded':return self.reply('Invalid origin',403)
                size=int(self.headers.get('Content-Length',0))
                if not 0<=size<=24000:raise ValueError()
                d={k:v[0] for k,v in parse_qs(self.rfile.read(size).decode(),max_num_fields=10).items()}
                if self.path=='/logout':return self.reply('',303,'')
            elif self.path!='/':return self.reply('Not found',404)
            jar=SimpleCookie(self.headers.get('Cookie',''))
            key=d.get('key','').strip() if post and self.path=='/login' else jar['__Host-bv'].value if '__Host-bv' in jar else ''
            if not post and not key:
                return self.reply('<header><b>Buildverse / Invitation only</b><h1>India & Saudi Arabia</h1>Project briefs, bids and client review</header><section>'+form('login',field('key','Private access code','password',32),'Open workspace')+'</section>')
            with psycopg.connect(os.environ['DATABASE_URL'],row_factory=dict_row,connect_timeout=12) as db:
                u=member(db,key)
                if not u:return self.reply('Invalid or expired access. <a href="/">Sign in</a>',401,'')
                if post:
                    if self.path!='/login':update(db,u,self.path,d)
                    db.commit()
                    return self.reply('',303,key if self.path=='/login' else None)
                return self.reply(board(db,u))
        except (KeyError,ValueError,psycopg.IntegrityError):return self.reply('Check the details and project status. <a href="/">Return</a>',400)
        except Exception as ex:
            logging.error('Request failed %s',type(ex).__name__)
            return self.reply('Service unavailable. <a href="/">Retry</a>',503)
    do_POST=do_GET
if __name__=='__main__':ThreadingHTTPServer(('0.0.0.0',int(os.getenv('PORT','10000'))),Handler).serve_forever()
