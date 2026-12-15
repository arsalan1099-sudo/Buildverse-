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
        if client and p['preferred']:out+=pay_ui(db,u,p)
        out+='</section>'
    return out
import base64, hmac, secrets, time, json, urllib.request
from urllib.parse import urlencode,urlsplit
ORIGIN='https://aasaa-buildverse-pilot.onrender.com'
def digest(v):return hashlib.sha256(v.encode()).hexdigest()
def totp(s,n):
    data=hmac.digest(base64.b32decode(s),n.to_bytes(8,'big'),'sha1')
    off=data[-1]&15
    return '%06d'%((int.from_bytes(data[off:off+4],'big')&0x7fffffff)%1000000)
def step(secret,otp):
    n=int(time.time())//30
    return next((i for i in [n,n-1,n+1] if hmac.compare_digest(totp(secret,i),otp if otp.isascii() else '')),None)
def allowed(db,u,otp):
    auth=db.execute('SELECT *,locked_until>now() AS blocked FROM bv_auth WHERE uid=%s FOR UPDATE',(u['id'],)).fetchone()
    if not auth:return True
    if auth['blocked']:return False
    n=step(auth['secret'],otp)
    if n is None or n<=auth['last_step']:
        db.execute("UPDATE bv_auth SET failures=(failures+1)%%5,locked_until=CASE WHEN failures>=4 THEN now()+interval '5 minutes' END WHERE uid=%s",(u['id'],))
        return False
    db.execute('UPDATE bv_auth SET failures=0,last_step=%s WHERE uid=%s',(n,u['id']))
    return True
OTP='<label>Authenticator code (if enabled)<input name="otp" inputmode="numeric" autocomplete="one-time-code" pattern="[0-9]{6}" maxlength="6"></label>'
def google_ready():return all(os.getenv(x) for x in ('GOOGLE_CLIENT_ID','GOOGLE_CLIENT_SECRET','GOOGLE_SUBJECTS'))
def api(url,body=None,headers=None):
    with urllib.request.urlopen(urllib.request.Request(url,data=body,headers=headers or {}),timeout=10) as r:return json.load(r)
def google_start(handler):
    state=secrets.token_hex(32)
    url='https://accounts.google.com/o/oauth2/v2/auth?'+urlencode(dict(client_id=os.environ['GOOGLE_CLIENT_ID'],redirect_uri=ORIGIN+'/google/callback',response_type='code',scope='openid email',state=state,prompt='select_account'))
    handler.send_response(302);handler.send_header('Location',url);handler.send_header('Set-Cookie','__Host-bvstate='+state+'; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=300');handler.end_headers()
def google_user(db,jar,path):
    qs=parse_qs(urlsplit(path).query)
    if not hmac.compare_digest(jar['__Host-bvstate'].value,qs['state'][0]):raise ValueError()
    token=api('https://oauth2.googleapis.com/token',urlencode(dict(code=qs['code'][0],client_id=os.environ['GOOGLE_CLIENT_ID'],client_secret=os.environ['GOOGLE_CLIENT_SECRET'],redirect_uri=ORIGIN+'/google/callback',grant_type='authorization_code')).encode())
    info=api('https://openidconnect.googleapis.com/v1/userinfo',headers={'Authorization':'Bearer '+token['access_token']})
    if info.get('email_verified') is not True:return None
    uid=json.loads(os.environ['GOOGLE_SUBJECTS']).get(info['sub'])
    if not uid:return None
    return db.execute('SELECT id,label,kind,market FROM members WHERE enabled AND id=%s AND NOT EXISTS(SELECT 1 FROM bv_auth WHERE uid=members.id)',(int(uid),)).fetchone()
def provider(m):
    if m=='IN':
        k=os.getenv('RAZORPAY_KEY_ID','');s=os.getenv('RAZORPAY_KEY_SECRET','')
        if k.startswith('rzp_test_') and s:return ('https://api.razorpay.com/v1/payment_links',k+':'+s)
    else:
        k=os.getenv('MOYASAR_SECRET_KEY','')
        if k.startswith('sk_test_'):return ('https://api.moyasar.com/v1/invoices',k+':')
def pay_ui(db,u,p):
    if not provider(u['market']):return '<p>Sandbox checkout is not configured.</p>'
    row=db.execute('SELECT * FROM bv_checkout WHERE project_id=%s',(p['id'],)).fetchone()
    hidden='<input type="hidden" name="project" value="%d">'%p['id']
    if not row:return form('checkout',hidden+'<label><input type="checkbox" name="approve" value="yes" required> Create a test invoice for the preferred fee. Use test details only.</label>','Create sandbox checkout')
    if row['state']=='paid':return '<p>Sandbox payment verified. No real funds moved.</p>'
    if not row['url']:return '<p>Pending provider review. Do not retry.</p>'
    return '<a rel="noreferrer" href="'+esc(row['url'])+'">Open sandbox checkout</a>'+form('check',hidden,'Verify sandbox payment')
def checkout(db,u,d,path):
    m=u['market'];cfg=provider(m)
    if u['kind']!='client' or not cfg:raise ValueError()
    pid=num(d,'project')
    p=db.execute('SELECT b.fee FROM projects p JOIN bids b ON p.preferred=b.id WHERE p.id=%s AND p.owner_id=%s FOR UPDATE OF p',(pid,u['id'])).fetchone()
    if not p:raise ValueError()
    amount=p['fee']*100
    base,auth=cfg
    headers={'Authorization':'Basic '+base64.b64encode(auth.encode()).decode(),'Content-Type':'application/json'}
    if path=='/checkout':
        if d.get('approve')!='yes':raise ValueError()
        ref=secrets.token_hex(12)
        db.execute('INSERT INTO bv_checkout(project_id,ref) VALUES(%s,%s)',(pid,ref))
        db.commit()
        payload=dict(amount=amount,currency=CASH[m],description='Buildverse test '+ref)
        if m=='IN':payload.update(reference_id=ref,accept_partial=False)
        else:payload.update(success_url=ORIGIN+'/',back_url=ORIGIN+'/')
        result=api(base,json.dumps(payload).encode(),headers)
        url=result['short_url' if m=='IN' else 'url']
        host=urlsplit(url)
        if host.scheme!='https' or not any(host.hostname==x or host.hostname.endswith('.'+x) for x in ('rzp.io','razorpay.com','moyasar.com','rzp.co')):raise ValueError()
        db.execute("UPDATE bv_checkout SET external_id=%s,url=%s,state='pending' WHERE project_id=%s",(result['id'],url,pid))
    else:
        r=db.execute('SELECT * FROM bv_checkout WHERE project_id=%s',(pid,)).fetchone()
        if not r or not r['external_id']:raise ValueError()
        v=api(base+'/'+r['external_id'],headers=headers)
        if v['id']!=r['external_id'] or v['currency']!=CASH[m] or v['amount']!=amount or v['status']!='paid':raise ValueError()
        if m=='IN' and (v['amount_paid']!=amount or v['reference_id']!=r['ref']):raise ValueError()
        db.execute("UPDATE bv_checkout SET state='paid' WHERE project_id=%s",(pid,))

class Handler(BaseHTTPRequestHandler):
    def connect(self):return psycopg.connect(os.environ["DATABASE_URL"],row_factory=dict_row,connect_timeout=12)
    def log_message(self,*args):pass
    def reply(self,s,status=200,cookie=None):
        body=('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Buildverse | Pilot</title><style>'+STYLE+'</style><body>'+s+'<small>Private pilot · Test data only · Singapore database · No payments</small></body></html>').encode()
        self.send_response(status)
        self.send_header('Content-Type','text/html; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.send_header('Referrer-Policy','same-origin')
        self.send_header('X-Robots-Tag','noindex, nofollow')
        if cookie is not None:self.send_header('Set-Cookie','__Host-bv='+cookie+'; Secure; HttpOnly; SameSite=Strict; Path=/; Max-Age='+('28800' if cookie else '0'))
        if status==303:self.send_header('Location','/')
        self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
    def do_GET(self):
        post=self.command=='POST'
        try:
            if self.path=='/healthz' and not post:return self.reply('Buildverse 2.1 | IN + SA login, bid, preference and OTP startup checks passed')
            if post:
                if self.headers.get('Origin')!='https://'+self.headers.get('Host','') or self.headers.get_content_type()!='application/x-www-form-urlencoded':return self.reply('Invalid origin',403)
                size=int(self.headers.get('Content-Length',0))
                if not 0<=size<=24000:raise ValueError()
                d={k:v[0] for k,v in parse_qs(self.rfile.read(size).decode(),max_num_fields=10).items()}
            jar=SimpleCookie(self.headers.get('Cookie',''))
            key=jar['__Host-bv'].value if '__Host-bv' in jar else ''
            sid=digest(key)
            google=self.path.startswith('/google/callback?') and google_ready() and not post
            if self.path=='/google' and google_ready() and not post:return google_start(self)
            if not post and not google and self.path!='/':return self.reply('Not found',404)
            if not post and not key and not google:
                link='<a href="/google">Continue with Google</a>' if google_ready() else ''
                return self.reply('<header><b>Buildverse / Private pilot 2.1</b><h1>India & Saudi Arabia</h1>Project briefs, bids and client review</header><section>'+form('login',field('key','Private access code','password',32)+OTP,'Open workspace')+link+'</section>')
            with self.connect() as db:
                if (post and self.path=='/login') or google:
                    u=google_user(db,jar,self.path) if google else member(db,d.get('key','').strip())
                    if not u or (not google and not allowed(db,u,d.get('otp','').strip())):
                        db.commit()
                        return self.reply('Login not accepted. Check the access code and OTP. <a href="/">Return</a>',401,'')
                    new=secrets.token_hex(32)
                    db.execute('DELETE FROM bv_sessions WHERE expires<=now() OR digest=%s',(sid,))
                    db.execute('INSERT INTO bv_sessions(digest,uid) VALUES(%s,%s)',(digest(new),u['id']))
                    db.commit()
                    return self.reply('',303,new)
                u=db.execute('SELECT m.id,m.kind,m.market,m.label,s.setup,EXISTS(SELECT 1 FROM bv_auth a WHERE a.uid=m.id) AS secured FROM members m JOIN bv_sessions s ON s.uid=m.id WHERE m.enabled AND s.digest=%s AND s.expires>now()',(sid,)).fetchone()
                if not u:return self.reply('Session expired. <a href="/">Sign in</a>',401,'')
                if post:
                    if self.path=='/logout':
                        db.execute('DELETE FROM bv_sessions WHERE digest=%s',(sid,));db.commit()
                        return self.reply('',303,'')
                    if self.path=='/setup' and not u['secured']:
                        secret=base64.b32encode(secrets.token_bytes(20)).decode()
                        db.execute('UPDATE bv_sessions SET setup=%s WHERE digest=%s',(secret,sid))
                        db.commit()
                        return self.reply('<section>In your authenticator app, add a time-based key for '+esc(u['label'])+'. Keep this setup key private and save a secure recovery copy.<p>'+secret+'</p>'+form('enable',OTP.replace('if enabled','required'),'Verify and enable OTP')+'<a href="/">Cancel</a></section>')
                    if self.path=='/enable' and u['setup'] and not u['secured']:
                        n=step(u['setup'],d['otp'])
                        if n is None:raise ValueError()
                        db.execute('INSERT INTO bv_auth(uid,secret,last_step) VALUES(%s,%s,%s)',(u['id'],u['setup'],n))
                        db.execute('DELETE FROM bv_sessions WHERE uid=%s',(u['id'],));db.commit()
                        return self.reply('OTP enabled. Wait for a fresh code. <a href="/">Sign in</a>',200,'')
                    elif self.path in ('/checkout','/check'):checkout(db,u,d,self.path)
                    else:update(db,u,self.path,d)
                    db.commit()
                    return self.reply('',303)
                extra='<section>Authenticator OTP enabled</section>' if u['secured'] else form('setup','','Set up authenticator OTP')
                return self.reply(board(db,u)+extra)
        except (KeyError,ValueError,psycopg.IntegrityError):return self.reply('Check the details and project status. <a href="/">Return</a>',400)
        except Exception as ex:
            logging.error('Request failed %s',type(ex).__name__)
            return self.reply('Service unavailable. <a href="/">Retry</a>',503)
    do_POST=do_GET
def verify_release():
    import http.client,threading,contextlib
    with psycopg.connect(os.environ['DATABASE_URL'],row_factory=dict_row,connect_timeout=15) as conn:
        for name in ('members','projects','bids','bv_sessions','bv_auth','bv_checkout'):
            conn.execute('CREATE TEMP TABLE '+name+' (LIKE public.'+name+' INCLUDING ALL)')
        class Probe(Handler):
            def connect(self):return contextlib.nullcontext(conn)
        srv=ThreadingHTTPServer(('127.0.0.1',0),Probe)
        threading.Thread(target=srv.serve_forever,daemon=True).start()
        def request(path='/',fields=None,cookie='',expected=200):
            h=http.client.HTTPConnection('127.0.0.1',srv.server_port,timeout=10)
            h.request('GET' if fields is None else 'POST',path,None if fields is None else urlencode(fields),{'Origin':ORIGIN,'Host':urlsplit(ORIGIN).hostname,'Content-Type':'application/x-www-form-urlencoded','Cookie':cookie})
            r=h.getresponse();body=r.read().decode();h.close()
            if r.status!=expected:raise RuntimeError('Probe '+path+' returned '+str(r.status))
            return (r.getheader('Set-Cookie') or '').split(';')[0],body
        try:
            for m in ('IN','SA'):
                users=[]
                for role in ('client','professional'):
                    pin=secrets.token_hex(16)
                    conn.execute('INSERT INTO members(label,market,kind,digest) VALUES(%s,%s,%s,%s)',(m+role,m,role,digest(pin)))
                    conn.commit()
                    cookie=request('/login',dict(key=pin),expected=303)[0]
                    users.append(cookie)
                a,b=users
                request('/project',dict(title='Probe '+m,city=CITIES[m][0],scope='Sample',budget='100'),a,303)
                pid=conn.execute('SELECT max(id) AS n FROM projects').fetchone()['n']
                body=request(cookie=b)[1]
                if 'Probe '+m not in body or (m=='SA' and 'Probe IN' in body):raise RuntimeError('market')
                request('/quote',dict(project=pid,fee=70,days=3,note='Draft'),b,303)
                bid=conn.execute('SELECT max(id) AS n FROM bids').fetchone()['n']
                request('/prefer',dict(bid=bid,approve='yes'),b,400)
                request('/prefer',dict(bid=bid,approve='yes'),a,303)
                if 'Preferred quote' not in request(cookie=a)[1]:raise RuntimeError('preference')
                request('/logout',{},a,303);request(cookie=a,expected=401)
                request('/setup',{},b)
                secret=conn.execute('SELECT setup FROM bv_sessions WHERE setup IS NOT NULL').fetchone()['setup']
                n=int(time.time())//30
                request('/enable',dict(otp=totp(secret,n)),b)
                request('/login',dict(key=pin,otp=totp(secret,n)),expected=401)
                request('/login',dict(key=pin,otp=totp(secret,n+1)),expected=303)
        finally:srv.shutdown();srv.server_close()
    print('PASS private HTTP probe: IN SA, login, role isolation, preference, logout, OTP replay rejection',flush=True)
if __name__=='__main__':
    verify_release()
    ThreadingHTTPServer(('0.0.0.0',int(os.getenv('PORT','10000'))),Handler).serve_forever()
