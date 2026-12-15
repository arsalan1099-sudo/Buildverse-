import sys,types,sqlite3
sys.modules['psycopg']=types.ModuleType('psycopg')
sys.modules['psycopg.rows']=types.SimpleNamespace(dict_row=dict)
import app
class DB:
 def __init__(self):
  self.c=sqlite3.connect(':memory:');self.c.row_factory=sqlite3.Row
  self.c.executescript("""create table members(id integer primary key,kind,market,label,enabled,digest);
  create table projects(id integer primary key,owner_id,city,title,scope,budget,preferred);
  create table bids(id integer primary key, project_id,pro,fee,days,note,unique(project_id,pro));""")
 def execute(self,q,args):
  return self.c.execute(q.replace('%s','?').replace(' FOR UPDATE OF p','').replace('UPDATE projects p','UPDATE projects AS p'),args)
db=DB()
users=[]
for i,(kind,market) in enumerate([('client','IN'),('professional','IN'),('client','SA'),('professional','SA'),('client','IN')],1):
 db.execute('insert into members values(?,?,?,?,1,?)',(i,kind,market,kind,app.hashlib.sha256(('%032d'%i).encode()).hexdigest()))
 users.append(app.member(db,'%032d'%i))
a,b,c,d,e=users
def reject(u,path,data):
 try:app.update(db,u,path,data)
 except (ValueError,sqlite3.IntegrityError):return
 raise AssertionError()
post=dict(city='Malegaon',title='<private>',scope='Office',budget='123')
offer=dict(project='1',fee='100',days='4',note='test')
pref=dict(bid='1',approve='yes')
reject(b,'/project',post);reject(c,'/project',post)
app.update(db,a,'/project',post)
assert '&lt;private&gt;' in app.board(db,b)
for u in [c,d,e]:assert 'Office' not in app.board(db,u)
reject(d,'/quote',offer);reject(a,'/quote',offer);app.update(db,b,'/quote',offer);reject(b,'/quote',offer)
for u in [b,c,d,e]:reject(u,'/prefer',pref)
reject(a,'/prefer',dict(bid='1'));app.update(db,a,'/prefer',pref)
assert 'Preferred quote' in app.board(db,a)
app.update(db,c,'/project',dict(post,city='Jeddah',scope='جدة'));assert 'جدة' in app.board(db,d) and 'جدة' not in app.board(db,a)
print('PASS market isolation, owner controls, quote, review, duplicate, Arabic')
import os,base64
assert app.totp(base64.b32encode(b'12345678901234567890'),1)=='287082'
db.c.execute('create table bv_checkout(project_id integer primary key,ref,external_id,url,state)')
db.commit=db.c.commit
os.environ.update(RAZORPAY_KEY_ID='rzp_test_fixture',RAZORPAY_KEY_SECRET='mock',MOYASAR_SECRET_KEY='sk_test_fixture')
def stub(url,body=None,headers=None):
 if body:
  return dict(id='sandbox',short_url='https://rzp.io/test',url='https://moyasar.com/sample')
 return dict(id='sandbox',amount=10000,amount_paid=10000,status='paid',currency=app.CASH[user['market']],reference_id=db.c.execute('select ref from bv_checkout where project_id=?',(pid,)).fetchone()[0])
app.api=stub
app.update(db,d,'/quote',dict(offer,project=2));app.update(db,c,'/prefer',dict(pref,bid=2))
for pid,user in [(1,a),(2,c)]:
 params=dict(project=pid,approve='yes')
 app.checkout(db,user,params,'/checkout')
 app.checkout(db,user,params,'/check')
 assert 'Sandbox payment verified' in app.board(db,user)
print('PASS mocked gateway tests and OTP vector')
import json
from http.cookies import SimpleCookie
db.c.execute('create table bv_auth(uid integer primary key,secret,last_step)')
os.environ.update(GOOGLE_CLIENT_ID='fixture',GOOGLE_CLIENT_SECRET='fixture',GOOGLE_SUBJECTS=json.dumps({'member-a':1}))
assert app.google_ready()
class Capture:
 def __init__(self):self.headers={}
 def send_response(self,s):assert s==302
 def send_header(self,k,v):self.headers[k]=v
 def end_headers(self):pass
handler=Capture()
app.google_start(handler)
jar=SimpleCookie(handler.headers['Set-Cookie'])
state=jar['__Host-bvstate'].value
assert state in handler.headers['Location']
def oauth(url,body=None,headers=None):
 if body:
  assert b'code=fixture' in body
  return {'access_token':'fixture'}
 assert headers['Authorization']=='Bearer fixture'
 return identity
app.api=oauth
path='/google/callback?code=fixture&state='+state
identity={'email_verified':True,'sub':'member-a'}
assert app.google_user(db,jar,path)['id']==1
identity['email_verified']=False
assert not app.google_user(db,jar,path)
identity={'email_verified':True,'sub':'not-in-pilot'}
assert not app.google_user(db,jar,path)
identity['sub']='member-a'
db.c.execute("insert into bv_auth values(1,'fixture',23)")
assert not app.google_user(db,jar,path)
try:app.google_user(db,jar,path+'X')
except ValueError:pass
else:raise AssertionError('wrong state')
print('PASS mocked Google OAuth invite, verified email, OTP separation, state')
def require_reject(u):
 try:app.checkout(db,u,{'project':1},'/check')
 except ValueError:return
 raise AssertionError('Unexpected receipt accepted')
user=a;pid=1
for key,bad in [('status','pending'),('amount',99),('currency','SAR'),('id','mismatch'),('amount_paid',1),('reference_id','wrong')]:
 app.api=lambda *args,**kwargs: {**stub(*args,**kwargs),key:bad}
 require_reject(a)
require_reject(b);require_reject(c);require_reject(e)
os.environ.update(RAZORPAY_KEY_ID='live-disabled',MOYASAR_SECRET_KEY='live-disabled')
assert not app.provider('IN') and not app.provider('SA')
print('PASS receipt mismatches rejected, cross-account checks and live-mode refusal')
