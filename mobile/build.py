import struct,hashlib,zlib,zipfile,io,os
def pack(f,*args):return struct.pack('<'+f,*args)
def I(*x):return pack('I'*len(x),*x)
def H(*x):return pack('H'*len(x),*x)
def align(s):return s+b'\0'*(-len(s)%4)
def u(n):return bytes([n]) if n<128 else bytes([128+n%128])+u(n>>7)
pkg='com.aasaa.buildverse.mvp'
activity=pkg+'.MainActivity'
def manifest():
 ids={'theme':0x1010000,'label':0x1010001,'name':0x1010003,'exported':0x1010010,'configChanges':0x101001f,'minSdkVersion':0x101020c,'versionCode':0x101021b,'versionName':0x101021c,'targetSdkVersion':0x1010270,'allowBackup':0x1010280,'hardwareAccelerated':0x10102d3,'usesCleartextTraffic':0x10104ec}
 strings=list(ids)
 def idx(s):
  if s not in strings:strings.append(s)
  return strings.index(s)
 ns=idx('http://schemas.android.com/apk/res/android');prefix=idx('android');no=0xffffffff
 def chunk(t,head,data):return H(t,8+len(head))+I(8+len(head)+len(data))+head+data
 def node(t,b):return chunk(t,I(1,no),b)
 def tag(name,attrs={},body=b''):
  a=b''
  for k,v in sorted(attrs.items(),key=lambda x:ids.get(x[0],0)):
   if isinstance(v,str):t,n=3,idx(v)
   elif isinstance(v,bool):t,n=18,no if v else 0
   elif k=='theme':t,n=1,v
   else:t,n=16,v
   a+=I(ns if k in ids else no,idx(k),n if t==3 else no,8+(t<<24),n)
  b=I(no,idx(name))
  return node(258,b+H(20,20,len(attrs),0,0,0)+a)+body+node(259,b)
 filt=tag('intent-filter',{},tag('action',{'name':'android.intent.action.MAIN'})+tag('category',{'name':'android.intent.category.LAUNCHER'}))
 act=tag('activity',{'name':activity,'exported':True,'configChanges':0x4a0},filt)
 app=tag('application',{'label':'Buildverse','theme':0x01030241,'allowBackup':False,'hardwareAccelerated':True,'usesCleartextTraffic':False},act)
 tree=tag('manifest',{'package':pkg,'versionCode':4,'versionName':'2.2.0'},tag('uses-sdk',{'minSdkVersion':26,'targetSdkVersion':34})+tag('uses-permission',{'name':'android.permission.INTERNET'})+app)
 def pool(strings):
  buf=ofs=b''
  for s in strings:
   ofs+=I(len(buf));buf+=H(len(s))+s.encode('utf-16le')+H(0)
  return chunk(1,I(len(strings),0,0,28+len(ofs),0),ofs+align(buf))
 return chunk(3,b'',pool(strings)+chunk(384,b'',I(*ids.values()))+node(256,I(prefix,ns))+tree+node(257,I(prefix,ns)))
def dex():
 A='Landroid/app/Activity;';M='L'+activity.replace('.','/')+';';W='Landroid/webkit/WebView;';S='Landroid/webkit/WebSettings;';C='Landroid/webkit/WebChromeClient;';V='V';B='Landroid/os/Bundle;';Z='Z';T='Ljava/lang/String;'
 url='file:///android_asset/index.html'
 methods=[]
 def method(c,n,r=V,*args):
  m=(c,n,(r,args));methods.append(m);return m
 sup=method(A,'<init>');init=method(M,'<init>');base=method(A,'onCreate',V,B);create=method(M,'onCreate',V,B)
 web=method(W,'<init>',V,'Landroid/content/Context;');get=method(W,'getSettings',S)
 opts=[method(S,'set'+s,V,Z) for s in ['JavaScriptEnabled','DomStorageEnabled','AllowFileAccess','AllowContentAccess','BlockNetworkLoads']]
 chrome=method(C,'<init>');attach=method(W,'setWebChromeClient',V,C);content=method(A,'setContentView',V,'Landroid/view/View;');load=method(W,'loadUrl',V,T)
 client='Landroid/webkit/WebViewClient;'
 construct=method(client,'<init>');bind=method(W,'setWebViewClient',V,client)
 back=method(M,'onBackPressed');finish=method(A,'finish');setid=method('Landroid/view/View;','setId',V,'I')
 find=method(A,'findViewById','Landroid/view/View;','I');current=method(W,'getUrl',T);equals=method(T,'equals',Z,'Ljava/lang/Object;')
 protos=sorted(set(m[2] for m in methods));types=sorted({c for c,n,p in methods}|{x for r,args in protos for x in (r,*args)})
 def short(p):return ''.join(t[0] for t in [p[0],*p[1]])
 strings=sorted(set(types+[n for c,n,p in methods]+[short(p) for p in protos]+[url]))
 methods.sort();st=strings.index;ty=types.index;mi=methods.index
 so=112;to=so+4*len(strings);po=to+4*len(types);mo=po+12*len(protos);co=mo+8*len(methods);off=co+32
 data=bytearray()
 def pos():return off+len(data)
 def put(s):i=pos();data.extend(s);return i
 maps=[(0,1,0),(1,len(strings),so),(2,len(types),to),(3,len(protos),po),(5,len(methods),mo),(6,1,co),(8194,len(strings),off)]
 si=b''.join(I(put(u(len(s))+s.encode()+b'\0')) for s in strings)
 ti=I(*map(st,types));data[:]=align(data)
 lists=sorted(set(a for r,a in protos if a));maps.append((4097,len(lists),pos()))
 offsets={a:put(align(I(len(a))+H(*map(ty,a)))) for a in lists}
 pi=b''.join(I(st(short(p)),ty(p[0]),offsets.get(p[1],0)) for p in protos)
 meth=b''.join(H(ty(c),protos.index(p))+I(st(n)) for c,n,p in methods)
 def call(op,m,*regs):return [op+len(regs)*4096,mi(m),sum(x<<(4*i) for i,x in enumerate(regs))]
 def code(regs,ins,ops):return put(align(H(regs,ins,2,0)+I(0,len(ops))+H(*ops)))
 maps.append((8193,3,pos()));ic=code(1,1,call(0x70,sup,0)+[14])
 ops=call(0x6f,base,3,4)+[0x22,ty(W)]+call(0x70,web,0,3)+call(0x6e,get,0)+[0x10c]
 for m,b in zip(opts,[1,1,0,0,0]):ops+=[0x212+b*4096]+call(0x6e,m,1,2)
 ops+=[0x1212]+call(0x6e,setid,0,2)
 ops+=[0x122,ty(client)]+call(0x70,construct,1)+call(0x6e,bind,0,1)
 ops+=[0x122,ty(C)]+call(0x70,chrome,1)+call(0x6e,attach,0,1)+call(0x6e,content,3,0)+[0x11a,st(url)]+call(0x6e,load,0,1)+[14]
 oc=code(5,2,ops)
 ops=[0x1012]+call(0x6e,find,3,0)+[0x00c,0x01f,ty(W)]+call(0x6e,current,0)+[0x10c,0x21a,st(url)]+call(0x6e,equals,2,1)+[0x10a,0x138,6]+call(0x6e,finish,3)+[14]+call(0x6e,load,0,2)+[14]
 bc=code(4,1,ops)
 maps.append((8192,1,pos()));classoff=put(b''.join(map(u,[0,0,1,2,mi(init),65537,ic,mi(back),1,bc,mi(create)-mi(back),4,oc])))
 cls=I(ty(M),1,ty(A),0,0xffffffff,0,classoff,0)
 data[:]=align(data);mapoff=pos();maps.append((4096,1,mapoff));put(I(len(maps))+b''.join(I(*row) for row in maps))
 body=I(pos(),112,0x12345678,0,0,mapoff,len(strings),so,len(types),to,len(protos),po,0,0,len(methods),mo,1,co,len(data),off)+si+ti+pi+meth+cls+data
 rest=hashlib.sha1(body).digest()+body
 return b'dex\n035\0'+I(zlib.adler32(rest))+rest
def html():
 return b'''<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1"><button>Project desk</button><a href="https://aasaa-buildverse-pilot.onrender.com/">Online</a>''' 
from cryptography.hazmat.primitives.asymmetric import rsa,padding
from cryptography.hazmat.primitives import hashes,serialization as ser
from cryptography import x509
from datetime import datetime,timezone
def lp(b):return I(len(b))+b
def sign():
 if not os.path.exists('test.pem'):
  k=rsa.generate_private_key(public_exponent=65537,key_size=2048)
  with os.fdopen(os.open('test.pem',os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'wb') as f:f.write(k.private_bytes(ser.Encoding.PEM,ser.PrivateFormat.PKCS8,ser.NoEncryption()))
 k=ser.load_pem_private_key(open('test.pem','rb').read(),None)
 name=x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME,'Buildverse MVP Test')])
 cert=x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(k.public_key()).serial_number(10001).not_valid_before(datetime(2025,1,1,tzinfo=timezone.utc)).not_valid_after(datetime(2056,1,1,tzinfo=timezone.utc)).sign(k,hashes.SHA256()).public_bytes(ser.Encoding.DER)
 buf=io.BytesIO()
 with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
  z.writestr('AndroidManifest.xml',manifest());z.writestr('classes.dex',dex());z.writestr('assets/index.html',html())
 raw=buf.getvalue();cd=struct.unpack_from('<I',raw,-6)[0]
 sections=[raw[:cd],raw[cd:-22],raw[-22:]]
 sha=lambda b:hashlib.sha256(b).digest()
 digest=sha(b'\x5a'+I(3)+b''.join(sha(b'\xa5'+lp(s)) for s in sections))
 alg=I(0x103)
 signed=lp(lp(alg+lp(digest)))+lp(lp(cert))+lp(b'')
 sig=k.sign(signed,padding.PKCS1v15(),hashes.SHA256())
 signer=lp(signed)+lp(lp(alg+lp(sig)))+lp(k.public_key().public_bytes(ser.Encoding.DER,ser.PublicFormat.SubjectPublicKeyInfo))
 pair=I(0x7109871a)+lp(lp(signer))
 pair=pack('Q',len(pair))+pair
 size=pack('Q',len(pair)+24);block=size+pair+size+b'APK Sig Block 42'
 open('Buildverse-Pilot-2.2.apk','wb').write(raw[:cd]+block+raw[cd:-6]+I(cd+len(block))+raw[-2:])
if __name__=='__main__':sign()
