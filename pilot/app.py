"""Buildverse global pilot. INR split checkout requires explicit order approval."""
import os, re, hashlib, logging
from html import escape as esc
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from http.cookies import SimpleCookie
from urllib.parse import parse_qs
import psycopg
from psycopg.rows import dict_row

CITIES={'IN':['Malegaon','Nashik','Pune','Mumbai'],'SA':['Jeddah','Makkah','Madinah','Riyadh']}
REGIONS={'AW': ['Aruba', 'AWG'], 'AF': ['Afghanistan', 'AFN'], 'AO': ['Angola', 'AOA'], 'AI': ['Anguilla', 'XCD'], 'AX': ['Åland Islands', 'EUR'], 'AL': ['Albania', 'ALL'], 'AD': ['Andorra', 'EUR'], 'AE': ['United Arab Emirates', 'AED'], 'AR': ['Argentina', 'ARS'], 'AM': ['Armenia', 'AMD'], 'AS': ['American Samoa', 'USD'], 'AQ': ['Antarctica', 'USD'], 'TF': ['French Southern Territories', 'EUR'], 'AG': ['Antigua and Barbuda', 'XCD'], 'AU': ['Australia', 'AUD'], 'AT': ['Austria', 'EUR'], 'AZ': ['Azerbaijan', 'AZN'], 'BI': ['Burundi', 'BIF'], 'BE': ['Belgium', 'EUR'], 'BJ': ['Benin', 'XOF'], 'BQ': ['Bonaire, Sint Eustatius and Saba', 'USD'], 'BF': ['Burkina Faso', 'XOF'], 'BD': ['Bangladesh', 'BDT'], 'BG': ['Bulgaria', 'EUR'], 'BH': ['Bahrain', 'BHD'], 'BS': ['Bahamas', 'BSD'], 'BA': ['Bosnia and Herzegovina', 'BAM'], 'BL': ['Saint Barthélemy', 'EUR'], 'BY': ['Belarus', 'BYN'], 'BZ': ['Belize', 'BZD'], 'BM': ['Bermuda', 'BMD'], 'BO': ['Bolivia', 'BOB'], 'BR': ['Brazil', 'BRL'], 'BB': ['Barbados', 'BBD'], 'BN': ['Brunei Darussalam', 'BND'], 'BT': ['Bhutan', 'BTN'], 'BV': ['Bouvet Island', 'NOK'], 'BW': ['Botswana', 'BWP'], 'CF': ['Central African Republic', 'XAF'], 'CA': ['Canada', 'CAD'], 'CC': ['Cocos (Keeling) Islands', 'AUD'], 'CH': ['Switzerland', 'CHF'], 'CL': ['Chile', 'CLP'], 'CN': ['China', 'CNY'], 'CI': ["Côte d'Ivoire", 'XOF'], 'CM': ['Cameroon', 'XAF'], 'CD': ['Congo, The Democratic Republic of the', 'CDF'], 'CG': ['Congo', 'XAF'], 'CK': ['Cook Islands', 'NZD'], 'CO': ['Colombia', 'COP'], 'KM': ['Comoros', 'KMF'], 'CV': ['Cabo Verde', 'CVE'], 'CR': ['Costa Rica', 'CRC'], 'CU': ['Cuba', 'CUP'], 'CW': ['Curaçao', 'XCG'], 'CX': ['Christmas Island', 'AUD'], 'KY': ['Cayman Islands', 'KYD'], 'CY': ['Cyprus', 'EUR'], 'CZ': ['Czechia', 'CZK'], 'DE': ['Germany', 'EUR'], 'DJ': ['Djibouti', 'DJF'], 'DM': ['Dominica', 'XCD'], 'DK': ['Denmark', 'DKK'], 'DO': ['Dominican Republic', 'DOP'], 'DZ': ['Algeria', 'DZD'], 'EC': ['Ecuador', 'USD'], 'EG': ['Egypt', 'EGP'], 'ER': ['Eritrea', 'ERN'], 'EH': ['Western Sahara', 'MAD'], 'ES': ['Spain', 'EUR'], 'EE': ['Estonia', 'EUR'], 'ET': ['Ethiopia', 'ETB'], 'FI': ['Finland', 'EUR'], 'FJ': ['Fiji', 'FJD'], 'FK': ['Falkland Islands (Malvinas)', 'FKP'], 'FR': ['France', 'EUR'], 'FO': ['Faroe Islands', 'DKK'], 'FM': ['Micronesia, Federated States of', 'USD'], 'GA': ['Gabon', 'XAF'], 'GB': ['United Kingdom', 'GBP'], 'GE': ['Georgia', 'GEL'], 'GG': ['Guernsey', 'GBP'], 'GH': ['Ghana', 'GHS'], 'GI': ['Gibraltar', 'GIP'], 'GN': ['Guinea', 'GNF'], 'GP': ['Guadeloupe', 'EUR'], 'GM': ['Gambia', 'GMD'], 'GW': ['Guinea-Bissau', 'XOF'], 'GQ': ['Equatorial Guinea', 'XAF'], 'GR': ['Greece', 'EUR'], 'GD': ['Grenada', 'XCD'], 'GL': ['Greenland', 'DKK'], 'GT': ['Guatemala', 'GTQ'], 'GF': ['French Guiana', 'EUR'], 'GU': ['Guam', 'USD'], 'GY': ['Guyana', 'GYD'], 'HK': ['Hong Kong', 'HKD'], 'HM': ['Heard Island and McDonald Islands', 'AUD'], 'HN': ['Honduras', 'HNL'], 'HR': ['Croatia', 'EUR'], 'HT': ['Haiti', 'HTG'], 'HU': ['Hungary', 'HUF'], 'ID': ['Indonesia', 'IDR'], 'IM': ['Isle of Man', 'GBP'], 'IN': ['India', 'INR'], 'IO': ['British Indian Ocean Territory', 'USD'], 'IE': ['Ireland', 'EUR'], 'IR': ['Iran', 'IRR'], 'IQ': ['Iraq', 'IQD'], 'IS': ['Iceland', 'ISK'], 'IL': ['Israel', 'ILS'], 'IT': ['Italy', 'EUR'], 'JM': ['Jamaica', 'JMD'], 'JE': ['Jersey', 'GBP'], 'JO': ['Jordan', 'JOD'], 'JP': ['Japan', 'JPY'], 'KZ': ['Kazakhstan', 'KZT'], 'KE': ['Kenya', 'KES'], 'KG': ['Kyrgyzstan', 'KGS'], 'KH': ['Cambodia', 'KHR'], 'KI': ['Kiribati', 'AUD'], 'KN': ['Saint Kitts and Nevis', 'XCD'], 'KR': ['South Korea', 'KRW'], 'KW': ['Kuwait', 'KWD'], 'LA': ['Laos', 'LAK'], 'LB': ['Lebanon', 'LBP'], 'LR': ['Liberia', 'LRD'], 'LY': ['Libya', 'LYD'], 'LC': ['Saint Lucia', 'XCD'], 'LI': ['Liechtenstein', 'CHF'], 'LK': ['Sri Lanka', 'LKR'], 'LS': ['Lesotho', 'ZAR'], 'LT': ['Lithuania', 'EUR'], 'LU': ['Luxembourg', 'EUR'], 'LV': ['Latvia', 'EUR'], 'MO': ['Macao', 'MOP'], 'MF': ['Saint Martin (French part)', 'EUR'], 'MA': ['Morocco', 'MAD'], 'MC': ['Monaco', 'EUR'], 'MD': ['Moldova', 'MDL'], 'MG': ['Madagascar', 'MGA'], 'MV': ['Maldives', 'MVR'], 'MX': ['Mexico', 'MXN'], 'MH': ['Marshall Islands', 'USD'], 'MK': ['North Macedonia', 'MKD'], 'ML': ['Mali', 'XOF'], 'MT': ['Malta', 'EUR'], 'MM': ['Myanmar', 'MMK'], 'ME': ['Montenegro', 'EUR'], 'MN': ['Mongolia', 'MNT'], 'MP': ['Northern Mariana Islands', 'USD'], 'MZ': ['Mozambique', 'MZN'], 'MR': ['Mauritania', 'MRU'], 'MS': ['Montserrat', 'XCD'], 'MQ': ['Martinique', 'EUR'], 'MU': ['Mauritius', 'MUR'], 'MW': ['Malawi', 'MWK'], 'MY': ['Malaysia', 'MYR'], 'YT': ['Mayotte', 'EUR'], 'NA': ['Namibia', 'NAD'], 'NC': ['New Caledonia', 'XPF'], 'NE': ['Niger', 'XOF'], 'NF': ['Norfolk Island', 'AUD'], 'NG': ['Nigeria', 'NGN'], 'NI': ['Nicaragua', 'NIO'], 'NU': ['Niue', 'NZD'], 'NL': ['Netherlands', 'EUR'], 'NO': ['Norway', 'NOK'], 'NP': ['Nepal', 'NPR'], 'NR': ['Nauru', 'AUD'], 'NZ': ['New Zealand', 'NZD'], 'OM': ['Oman', 'OMR'], 'PK': ['Pakistan', 'PKR'], 'PA': ['Panama', 'PAB'], 'PN': ['Pitcairn', 'NZD'], 'PE': ['Peru', 'PEN'], 'PH': ['Philippines', 'PHP'], 'PW': ['Palau', 'USD'], 'PG': ['Papua New Guinea', 'PGK'], 'PL': ['Poland', 'PLN'], 'PR': ['Puerto Rico', 'USD'], 'KP': ['North Korea', 'KPW'], 'PT': ['Portugal', 'EUR'], 'PY': ['Paraguay', 'PYG'], 'PS': ['Palestine, State of', 'ILS'], 'PF': ['French Polynesia', 'XPF'], 'QA': ['Qatar', 'QAR'], 'RE': ['Réunion', 'EUR'], 'RO': ['Romania', 'RON'], 'RU': ['Russian Federation', 'RUB'], 'RW': ['Rwanda', 'RWF'], 'SA': ['Saudi Arabia', 'SAR'], 'SD': ['Sudan', 'SDG'], 'SN': ['Senegal', 'XOF'], 'SG': ['Singapore', 'SGD'], 'GS': ['South Georgia and the South Sandwich Islands', 'GBP'], 'SH': ['Saint Helena, Ascension and Tristan da Cunha', 'SHP'], 'SJ': ['Svalbard and Jan Mayen', 'NOK'], 'SB': ['Solomon Islands', 'SBD'], 'SL': ['Sierra Leone', 'SLE'], 'SV': ['El Salvador', 'USD'], 'SM': ['San Marino', 'EUR'], 'SO': ['Somalia', 'SOS'], 'PM': ['Saint Pierre and Miquelon', 'EUR'], 'RS': ['Serbia', 'RSD'], 'SS': ['South Sudan', 'SSP'], 'ST': ['Sao Tome and Principe', 'STN'], 'SR': ['Suriname', 'SRD'], 'SK': ['Slovakia', 'EUR'], 'SI': ['Slovenia', 'EUR'], 'SE': ['Sweden', 'SEK'], 'SZ': ['Eswatini', 'SZL'], 'SX': ['Sint Maarten (Dutch part)', 'XCG'], 'SC': ['Seychelles', 'SCR'], 'SY': ['Syria', 'SYP'], 'TC': ['Turks and Caicos Islands', 'USD'], 'TD': ['Chad', 'XAF'], 'TG': ['Togo', 'XOF'], 'TH': ['Thailand', 'THB'], 'TJ': ['Tajikistan', 'TJS'], 'TK': ['Tokelau', 'NZD'], 'TM': ['Turkmenistan', 'TMT'], 'TL': ['Timor-Leste', 'USD'], 'TO': ['Tonga', 'TOP'], 'TT': ['Trinidad and Tobago', 'TTD'], 'TN': ['Tunisia', 'TND'], 'TR': ['Türkiye', 'TRY'], 'TV': ['Tuvalu', 'AUD'], 'TW': ['Taiwan', 'TWD'], 'TZ': ['Tanzania', 'TZS'], 'UG': ['Uganda', 'UGX'], 'UA': ['Ukraine', 'UAH'], 'UM': ['United States Minor Outlying Islands', 'USD'], 'UY': ['Uruguay', 'UYU'], 'US': ['United States', 'USD'], 'UZ': ['Uzbekistan', 'UZS'], 'VA': ['Holy See (Vatican City State)', 'EUR'], 'VC': ['Saint Vincent and the Grenadines', 'XCD'], 'VE': ['Venezuela', 'VES'], 'VG': ['Virgin Islands, British', 'USD'], 'VI': ['Virgin Islands, U.S.', 'USD'], 'VN': ['Vietnam', 'VND'], 'VU': ['Vanuatu', 'VUV'], 'WF': ['Wallis and Futuna', 'XPF'], 'WS': ['Samoa', 'WST'], 'YE': ['Yemen', 'YER'], 'ZA': ['South Africa', 'ZAR'], 'ZM': ['Zambia', 'ZMW'], 'ZW': ['Zimbabwe', 'ZWG']}
CASH={k:v[1] for k,v in REGIONS.items()}
NAMES={k:v[0] for k,v in REGIONS.items()}
ADMINCSS="""<style>body{max-width:1100px}.strip,.cells{display:flex;gap:12px;flex-wrap:wrap;align-items:center;justify-content:space-between}.cells>div{flex:1;min-width:105px}.cells strong{display:block;font-size:24px}.cells small{display:block}.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,310px),1fr));gap:14px}.tiles section{margin:0}.tag{background:#e2f2ea;padding:5px 10px;border-radius:10px;font-size:13px}.hold{background:#fae3cc}header h1{font-size:35px}header small{color:#bcddd5}header form{margin:0}.link{color:#124f48;padding:6px}details{margin:14px 0}summary{padding:5px 0}input[type=checkbox]{width:auto;display:inline}form button{margin-bottom:0}article{break-inside:avoid}nav{display:flex;flex-wrap:wrap;gap:14px;padding:10px 0}h3{margin:0 0 10px}select{max-width:100%}.muted{color:#536b67;font-size:14px}</style>"""
def options(current=''):
    return ''.join(f'<option value="{k}" {"selected" if k==current else ""}>{esc(NAMES[k])} · {CASH[k]}</option>' for k in sorted(NAMES,key=NAMES.get))
SERVICES={'Architecture':'Homes, offices and space planning','Interiors':'Layouts, finishes and furniture','Engineering':'Structures and building services','BIM and CAD':'Models, drawings and coordination','Construction':'Site work and specialist trades','Cost planning':'Quantity takeoffs and estimates'}
PUBLIC=''
def home():
    drawings=[
    'M6 68V29L45 9L88 25V68M6 29L48 43L88 25M48 43V68M6 47L48 60L88 44M16 32V50M26 36V53M36 39V56M58 39V55M68 34V51M78 30V47M20 68V52M70 68V52',
    'M12 55V31Q12 23 20 23H55Q62 23 62 31V53M12 37H6V61H69V37H62M12 53H62M36 24V53M12 61V69M62 61V69M80 67V25M70 25L75 9H85L90 25ZM72 67H88M77 30V37',
    'M4 51H92M4 57H92M16 69V13H21V69M75 69V13H80V69M4 48L16 17M21 17Q48 71 75 17M30 32V51M40 42V51M56 42V51M66 32V51M11 69H26M70 69H85',
    'M48 5L86 21L48 37L10 21ZM10 33L48 49L86 33M10 45L48 61L86 45M10 55L48 71L86 55M10 21V55M48 37V71M86 21V55M29 13L67 29M29 29L67 13',
    'M20 69V19H29V69M9 69H40M5 19V12H88V19ZM11 12L24 3L66 12M24 3V12M74 19V42L70 46H78L74 42M59 49H89V59H59ZM20 19L29 31L20 43L29 55L20 67M29 19L20 31L29 43L20 55L29 67',
    'M13 67V8H61V25M13 67H44M22 18H48M22 27H38M22 38H33V55H22ZM39 55V34H47M51 31H84V70H51ZM58 37H77V44H58ZM58 51H60M67 51H69M76 51H78M58 58H60M67 58H69M76 58H78M58 64H60M67 64H69M76 64H78']
    cards=''.join(f'<a href="/register?service={i}"><svg aria-hidden="true" viewBox="0 0 96 76"><circle cx="56" cy="36" r="31" fill="#e5efff"/><path d="{drawings[i]}" stroke="#214898" stroke-width="1.7" fill="none" stroke-linejoin="round"/></svg><div><strong>{k}</strong><small>{v}</small></div><span aria-hidden="true"><svg viewBox="0 0 20 20" style="display:block;width:18px;height:18px"><path stroke="currentColor" fill="none" stroke-width="1.8" d="M16 16L4 4M4 15V4H15"/></svg></span></a>' for i,(k,v) in enumerate(SERVICES.items()))
    return """<header class=hero id=stage><div class=pitch><b>عالمی تعمیراتی نیٹ ورک</b><h1>اپنی ٹیم چنیں۔<br><em>تعمیر شروع کریں۔</em></h1><p>اپنی ضرورت بتائیں، ماہرین کی پیشکشیں دیکھیں اور اپنے بجٹ کے مطابق فیصلہ کریں۔</p><div class=actions><a class=btn href="/register?role=client">منصوبہ شروع کریں</a><a class="btn alt" href="/register?role=professional">خدمات پیش کریں</a></div></div>
<div class=viewer><div class=orb></div><div class=mark>01 / 3D</div><canvas id=tower tabindex=0 aria-label="عمارت گھمانے کے لیے انگلی پھیریں یا تیر والے بٹن استعمال کریں"></canvas>
<div class=toolbar><button id=rotate>گھمائیں</button><button id=explode aria-pressed=false>منزلیں الگ کریں</button><button id=light aria-pressed=false>رات</button></div></div></header>
<div class=row id=services><h2>آپ کو کیا درکار ہے؟</h2><small>۲۴۹ ممالک اور علاقے</small></div><div class=grid>"""+cards+"""</div><section id=guide><h2>کام کیسے ہوگا؟</h2><div class=steps><div><b>01</b><h3>اندراج</h3><p>اپنا کردار اور ملک منتخب کریں۔ نجی کوڈ محفوظ رکھیں اور منظوری دیکھنے کے لیے اسے استعمال کریں۔</p></div><div><b>02</b><h3>کام کی تفصیل</h3><p>منظوری کے بعد کلائنٹ کام کی تفصیل، شہر اور بجٹ درج کرتا ہے۔</p></div><div><b>03</b><h3>پیشکش کا انتخاب</h3><p>ماہرین فیس اور مدت بتاتے ہیں۔ کلائنٹ پیشکشوں کا موازنہ کر کے انتخاب کرتا ہے۔</p></div></div></section><footer class=row><small>بلڈورس · آسا پرائیویٹ لمیٹڈ</small><a href="/payments">Buildverse Payments</a><a href="/founder">Founder sign-in</a></footer>""" + '<script>'+MODEL+'</script>'
MODEL="(()=>{\nconst $=s=>document.getElementById(s),canvas=$('tower'),ctx=canvas.getContext('2d'),pi=Math.PI;\nlet angle=.62,tilt=.34,night=false,gap=0,goal=0,frame=0,drag=null;\nconst ar=document.documentElement?.lang==='ar';const motion=matchMedia('(prefers-reduced-motion: reduce)');\nconst lerp=(a,b,f)=>a+(b-a)*f;\nfunction draw(){\n const w=canvas.clientWidth,h=canvas.clientHeight,d=Math.min(window.devicePixelRatio||1,2);\n if(!w||!h)return;\n const W=Math.round(w*d),H=Math.round(h*d);\n if(canvas.width!==W||canvas.height!==H){canvas.width=W;canvas.height=H}\n ctx.setTransform(1,0,0,1,0,0);ctx.clearRect(0,0,W,H);\n tilt=.34-gap*.18;const c=Math.cos(angle),s=Math.sin(angle),rise=Math.sqrt(1-tilt*tilt);\n const height=252+gap*170;\n const scale=Math.min(W/340,H/(height*rise+235*tilt+32));\n ctx.setTransform(scale,0,0,scale,W*.5,H*.5+(height*rise-53*tilt)*scale/2);\n function pt(x,y,z){return [x*c-y*s,(x*s+y*c)*tilt-z*rise]}\n function path(ps,fill,edge,width=.5){\n  ctx.beginPath();ctx.moveTo(...ps[0]);for(let k=1;k<ps.length;k++)ctx.lineTo(...ps[k]);\n  if(fill){ctx.closePath();ctx.fillStyle=fill;ctx.fill()}\n  if(edge){ctx.lineWidth=width;ctx.strokeStyle=edge;ctx.stroke()}\n }\n const rgb=(a,b,c)=>'rgb('+a+','+b+','+c+')';\n function ring(a,b,z,t=0,shift=0,round=.54){\n  let points=[];\n  for(let k=0;k<64;k++){\n   const f=v=>Math.sign(v)*Math.abs(v)**round;\n   let x=a*f(Math.cos(k*pi/32)),y=b*f(Math.sin(k*pi/32));\n   points.push(pt(x*Math.cos(t)-y*Math.sin(t)+shift,x*Math.sin(t)+y*Math.cos(t),z))\n  }\n  return points\n }\n function band(a,b,z,dz,t,shift,type,floor){\n  const bot=ring(a,b,z,t,shift),top=ring(a,b,z+dz,t,shift);\n  const glass=type==='glass',rail=type==='rail',base=type==='base';\n  if(!glass&&!rail)path(top,base?'#78938a':night?'#b2c8c5':'#fff7e5',night?'#bad4d5':'#fffbef');\n  for(let k=0;k<64;k++){\n   const j=(k+1)%64,dx=top[j][0]-top[k][0],dy=(top[j][1]-top[k][1])/tilt;\n   if(dx>=0)continue;\n   const u=.5+.5*dy/Math.hypot(dx,dy);\n   const lit=night&&((k*13+floor*19)%11)<4;\n   let color;\n   if(base)color=rgb(32+52*u,56+57*u,56+52*u);\n   else if(rail)color='rgba(183,222,213,.27)';\n   else if(glass){\n    color=ctx.createLinearGradient(0,top[j][1],0,bot[j][1]);\n    color.addColorStop(0,lit?'#a36839':'#0c252d');\n    color.addColorStop(1,lit?'#ffe3a5':night?'#274955':rgb(48+86*u,91+74*u,99+65*u))\n   }else color=night?rgb(57+100*u,88+95*u,100+85*u):rgb(146+108*u,146+96*u,136+81*u);\n   path([bot[k],bot[j],top[j],top[k]],color,rail?null:glass?'#203d40':color,glass?.45:.65);\n   if(glass){\n    path([top[k],bot[k]],null,k%4===0?'#e1af76':'#82a8aa',k%4===0?1.25:.35)\n   }else path([top[k],top[j]],null,rail?'#d2e4dd':night?'#ffc57b':'#fff8e8',rail?.5:.85);\n  }\n }\n const shadow=ctx.createRadialGradient(12,1,1,12,1,145);shadow.addColorStop(0,'rgba(0,8,17,.8)');shadow.addColorStop(1,'rgba(0,8,17,0)');\n ctx.save();ctx.scale(1,.41);ctx.fillStyle=shadow;ctx.fillRect(-145,-145,300,300);ctx.restore();\n for(let i=-6;i<=6;i++)for(const u of [0,1])path([-1,1].map(v=>pt(u?i*21:147*v,u?147*v:i*21,-5)),null,'rgba(168,216,202,.18)',.38);\n band(119,92,-4,6,0,0,'base',0);band(106,80,2,3,0,0,'slab',0);\n function tree(x,y,n){\n  const p=pt(x,y,5),q=pt(x,y,15+n);path([p,q],null,'#755d46',1.3);\n  for(let i=0;i<9;i++){\n   const X=q[0]+Math.cos(i*2.4)*i*.7,Y=q[1]+Math.sin(i*2.4)*i*.5,r=4+n*.4;\n   ctx.fillStyle=['#245446','#437157','#699265','#95b675'][i%4];\n   ctx.beginPath();ctx.arc(X,Y-i*.25,r,0,pi*2);ctx.fill()\n  }\n }\n const trees=[[-90,40],[-86,-54],[88,-47],[92,32],[70,62],[-57,-67],[-82,59],[40,-65]];\n for(const [x,y] of trees)if(x*s+y*c<0)tree(x,y,4);\n for(let f=0;f<10;f++){\n  const z=5+f*(24+gap*17),t=f*.103-.45,shift=Math.sin(f*.59)*9,a=79+5*Math.cos(f*.7);\n  if(f>0)band(a,55,z,4,t,shift,'slab',f);\n  band(a-13,43,z+4,20,t,shift,'glass',f);\n  band(a-2,53,z+4,6,t,shift,'rail',f);\n }\n band(84,56,height-7,5,.5,-7,'slab',10);\n band(58,35,height-2,1,.5,-7,'base',10);\n band(31,19,height-1,7,.5,-7,'glass',10);\n band(33,21,height+6,2,.5,-7,'slab',10);\n for(const [x,y] of trees)if(x*s+y*c>=0)tree(x,y,5)\n}\nfunction paint(){if(!frame)frame=requestAnimationFrame(()=>{frame=0;gap=motion.matches?goal:lerp(gap,goal,.16);if(Math.abs(gap-goal)<.005)gap=goal;draw();if(gap!==goal)paint()})}\ncanvas.onpointerdown=e=>{drag=[e.clientX,angle];canvas.setPointerCapture(e.pointerId)};\ncanvas.onpointermove=e=>{if(drag){angle=drag[1]+(e.clientX-drag[0])*.014;paint()}};\ncanvas.onpointercancel=canvas.onpointerup=canvas.onlostpointercapture=()=>{drag=null};\ncanvas.onkeydown=e=>{if(['ArrowLeft','ArrowRight'].includes(e.key)){e.preventDefault();angle+=e.key==='ArrowLeft'?-.32:.32;paint()}};\n$('rotate').onclick=()=>{angle+=pi/6;paint()};\n$('explode').onclick=()=>{goal=1-goal;$('explode').setAttribute('aria-pressed',String(!!goal));$('explode').textContent=goal?(ar?'ضم الطوابق':'منزلیں جوڑیں'):(ar?'فصل الطوابق':'منزلیں الگ کریں');paint()};\n$('light').onclick=()=>{night=!night;$('stage').classList.toggle('night',night);$('light').setAttribute('aria-pressed',String(night));$('light').textContent=night?(ar?'نهار':'دن'):(ar?'ليل':'رات');paint()};\naddEventListener('resize',paint);paint();\n})();\n"
THEME=':root{--ink:#10223d;--blue:#144fd5;--line:#dce4ee}\nbody{font:18px/1.78 "Noto Sans Arabic","Segoe UI",Tahoma,Arial,sans-serif;background:#f7f9fc;color:var(--ink);padding:0 5% 32px;max-width:1040px;min-height:100vh}\nbody:has(.hero){max-width:1460px;background:#fff}\na{color:var(--blue);text-underline-offset:5px}\n.top,.row,.actions,.toolbar,.brand,.links,.menu{display:flex;align-items:center;gap:18px}\n.top,.row{justify-content:space-between;flex-wrap:wrap}\n.top{padding:19px 0;margin-bottom:18px;border-bottom:1px solid var(--line);font-size:16px}\n.top a,.btn,.grid a{text-decoration:none;font-weight:700;color:var(--ink)}\n.brand{font-size:27px;gap:9px}.brand svg{width:39px;height:42px}\n.menu{gap:28px}.top a:hover:not(.btn){color:var(--blue)}\n.lang{font-size:15px;padding-inline-end:15px;border-inline-end:1px solid var(--line)}\nbutton,.btn{display:inline-flex;align-items:center;justify-content:center;width:auto;min-height:46px;background:var(--blue);color:white!important;font-size:17px;border:1px solid transparent;border-radius:11px;padding:8px 23px;font-weight:700;cursor:pointer;transition:background .18s}\nbutton:hover,.btn:hover{background:#0e39a0}.top .btn{padding:5px 19px;font-size:16px}\nheader,section{padding:clamp(20px,3vw,38px);border-radius:20px;border:1px solid var(--line);margin:18px auto}\nheader{background:#102951;color:white}header a,header small,header b{color:#d2e4ff}\nh1,h2,h3{font-family:inherit;font-weight:750;line-height:1.55;margin:0 0 10px}h1{font-size:34px}h2{font-size:26px}h3{font-size:21px}\np{margin:8px 0 20px;color:#425571}header p{color:inherit}small{color:#52637e;font-size:15px}\n.hero{display:grid;grid-template-columns:1fr 1fr;align-items:center;border:none;background:linear-gradient(105deg,#d7e8fd,#eff6ff 60%,#f2f7ff);overflow:hidden;position:relative;isolation:isolate;color:var(--ink);padding:0;border-radius:26px;margin:0 0 36px}\n.hero:before{content:"";position:absolute;inset:0;background-image:linear-gradient(#5380b91a 1px,transparent 1px),linear-gradient(90deg,#5380b91a 1px,transparent 1px);background-size:34px 34px;mask-image:linear-gradient(90deg,#000,transparent 68%);z-index:-2}\n.pitch{padding:38px 10% 38px 0}.pitch b{color:var(--blue);font-size:16px;display:flex;align-items:center;gap:10px}.pitch b:before{content:"";width:32px;height:3px;background:currentColor}\n.pitch h1{font-size:clamp(38px,4.5vw,70px);line-height:1.48;margin:12px 0}.pitch em{color:var(--blue);font-style:normal}.pitch p{max-width:455px;font-size:19px;color:#384e6a;margin-bottom:28px}\n.actions{gap:10px;flex-wrap:wrap}.alt{background:white;color:var(--ink)!important;border-color:#b8cbe1}.alt:hover{background:#dfeafe}\n.viewer{position:relative;padding:20px 0 23px;isolation:isolate;min-width:0}\n.orb{width:61%;position:absolute;aspect-ratio:1;border-radius:50%;left:19.5%;top:9%;background:linear-gradient(#80b1fb,#e0efff);z-index:-1}\n.mark{position:absolute;left:6%;top:7%;direction:ltr;color:#385686;font:12px monospace;letter-spacing:2px}\n#tower{display:block;width:100%;height:clamp(350px,32vw,472px);touch-action:pan-y;cursor:grab;filter:drop-shadow(0 12px 8px #17324a26)}\n.toolbar{justify-content:center;gap:5px;background:#ffffffed;width:fit-content;max-width:98%;border:1px solid #c8d9ef;border-radius:14px;margin:auto;padding:3px;box-shadow:0 6px 18px #183e7710}\n.toolbar button{background:transparent;color:#183557!important;margin:0;font-size:15px;padding:5px 13px;min-height:40px}\n.toolbar button:hover,.toolbar button[aria-pressed=true]{background:#dfebff;color:var(--blue)!important}\n.night{background:#0c1e38;color:white}.night :is(b,em,.mark,p){color:#bbd8ff}.night .orb{background:linear-gradient(#cfe6ff,#4d739e)}\n.grid,.steps{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:15px;margin:15px 0 36px}\n.grid a{display:flex;align-items:center;padding:20px;gap:16px;border:1px solid var(--line);border-radius:17px;transition:.2s}\n.grid svg{width:25%;max-width:92px;flex:none}.grid strong{font-size:21px}.grid small{display:block;font-weight:400;line-height:1.6}.grid span{margin-inline-start:auto;align-self:flex-start;color:var(--blue);font:20px Arial}\n.grid a:hover{border-color:#76a5fa;box-shadow:0 8px 25px #1a498212;transform:translateY(-3px)}\n#guide{background:#f4f8ff;border:none}.steps{margin:18px 0 0;gap:24px}.steps b{color:var(--blue);font:700 16px monospace}.steps p{margin:0;font-size:16px}\n.formbox,body:has(input[name=key]){max-width:680px}.formbox{margin:24px auto}\ninput,textarea,select{border:1px solid #c8d5e5;background:#fcfdff;padding:11px 14px;margin:6px 0 18px;font-size:17px}\ninput[type=checkbox]{width:19px;height:19px;display:inline;vertical-align:middle;margin:0 0 0 8px;accent-color:var(--blue)}\ninput[type=password],input[name=otp],.code{direction:ltr}.code{background:#e9f2ff;padding:14px;user-select:all;font:16px monospace}\nform>button{display:flex;width:100%;margin:18px 0 12px}label{font-weight:600;font-size:16px}\nfooter{padding:16px 0;font-size:16px}body>small{display:block;padding:16px 0;text-align:center;border-top:1px solid var(--line);margin-top:16px;font-size:14px}\n:focus-visible{outline:3px solid #ed921c;outline-offset:3px}\n@media(max-width:1050px){.grid{grid-template-columns:1fr 1fr}.pitch{padding-right:6%}.actions .btn{padding:9px 14px;font-size:16px}.menu{display:none}}\n@media(max-width:760px){\nbody{padding:0 4% 20px}.top{flex-wrap:nowrap;gap:6px;padding:13px 0;margin-bottom:13px}.top .btn{display:none}.links{gap:10px}.lang{padding-inline-end:9px}.brand{font-size:23px;gap:6px}.brand svg{width:32px}\n.hero{grid-template-columns:1fr;margin-bottom:24px;border-radius:20px}.hero:before{mask-image:linear-gradient(0deg,#000,transparent 60%)}.pitch{padding:22px 6% 2px;text-align:center}.pitch b,.actions{justify-content:center}.pitch b:before{display:none}\n.pitch h1{font-size:clamp(34px,9.6vw,48px);margin:6px 0}.pitch p{font-size:16px;margin:5px auto 14px;max-width:345px}.actions{gap:7px}.actions .btn{font-size:15px;padding:8px 10px;flex:1}\n.viewer{padding:6px 0 13px}.orb{width:min(59%,228px);left:50%;transform:translateX(-50%)}#tower{height:clamp(213px,60vw,299px)}.mark{font-size:10px}.toolbar button{font-size:14px;padding:4px 10px}\n.grid{gap:10px;margin:10px 0 24px}.grid a{display:block;position:relative;padding:14px}.grid svg{width:58px;display:block;margin-bottom:6px}.grid span{position:absolute;left:11px;top:12px}.grid strong{font-size:18px}.grid small{font-size:14px}.row{gap:6px}.row small{font-size:13px}h2{font-size:21px}.steps{grid-template-columns:1fr}.steps h3{display:inline;margin-right:10px}\n}\n@media(prefers-reduced-motion:reduce){*{transition:none!important}}\n'
def register_page(path):
    q=parse_qs(urlsplit(path).query)
    service=''.join(f'<option {"selected" if str(i)==q.get("service",[""])[0] else ""} value="{k}">{k}</option>' for i,k in enumerate(SERVICES))
    pro='selected' if q.get('role')==['professional'] else ''
    fields=f"""<label>Role<select name=role><option value=client>Client · Post a project</option><option value=professional {pro}>Professional · Offer services</option></select></label>
<label>Public alias<input name=label maxlength=45 required placeholder="Example: Studio 17"></label><label>Market<select name=market required><option value="">Choose a country or territory</option>{options()}</select></label><label>City<input name=city maxlength=80 required dir=auto></label><label>Main service<select name=service>{service}</select></label>
<label><input type=checkbox required name=consent value=yes> I agree to store these pilot details in Singapore for account review. I understand that members may see my alias on quotes.</label>"""
    return PUBLIC+'<section class=formbox><h2>Request pilot access</h2><p>Use a test alias. Leave out contact, identity and financial information. No payment is required.</p>'+form('register',fields,'Submit for review')+'<p><a href="/login">Check an existing application</a></p></section>'
def apply_public(db,d):
    market=d['market'];role=d['role'];service=d['service']
    if d.get('consent')!='yes' or market not in REGIONS or role not in ('client','professional') or service not in SERVICES:raise ValueError()
    alias=text(d,'label',45);city=text(d,'city',80)
    if any(x in alias+city for x in '@<>') or len(alias)<2:raise ValueError()
    key=secrets.token_hex(16)
    db.execute('SELECT pg_advisory_xact_lock(5298802)')
    if db.execute("SELECT count(*) AS n FROM bv_requests WHERE created>now()-interval '1 hour'").fetchone()['n']>=100:
        return PUBLIC+'<section>Applications are temporarily at capacity. Please try again in an hour.</section>',429
    row=db.execute('INSERT INTO bv_requests(label,kind,market,city,service,digest) VALUES(%s,%s,%s,%s,%s,%s) RETURNING id',(alias,role,market,city,service,digest(key))).fetchone()
    return PUBLIC+f"""<section class=formbox><h2>Application #{row['id']} received</h2><p>Awaiting founder approval. Save this private code now. It is shown only once and will become your sign-in code if approved.</p><p class=code>{key}</p><a href="/login">Check application status</a></section>""",201
def queue(db,user,market):
    require_founder(user)
    rows=db.execute("SELECT id,label,kind,market,city,service FROM bv_requests WHERE state='pending' ORDER BY id").fetchall()
    rows=[r for r in rows if not market or r['market']==market]
    out=f'<section id=requests><h2>Registration requests · {len(rows)}</h2><small>Self-reported pilot profiles. Check each request before granting access.</small>'
    for r in rows[:100]:
        out+=f"""<article><strong>#{r['id']} · {esc(r['label'])}</strong><p>{esc(r['city'])}, {esc(NAMES[r['market']])} · {esc(r['kind'])} · {esc(r['service'])}</p>"""
        if user['secured']:
            out+=form('review',f"""<input type=hidden name=request value="{r['id']}"><label>Decision<select name=decision required><option value="">Choose a decision</option><option value=approved>Approve</option><option value=declined>Decline</option></select></label><label>Internal reason<input name=reason minlength=3 maxlength=160 required></label><label><input type=checkbox name=confirm value=yes required> Confirm decision</label>""",'Record decision')
        out+='</article>'
    return out+'</section>'
def review(db,user,d):
    require_founder(user)
    decision=d['decision'];why=text(d,'reason',160)
    if not user['secured'] or d.get('confirm')!='yes' or decision not in ('approved','declined') or len(why)<3:raise ValueError()
    row=db.execute("UPDATE bv_requests SET state=%s,reviewed=now(),reviewer=%s,reason=%s WHERE id=%s AND state='pending' RETURNING *",(decision,user['id'],why,num(d,'request'))).fetchone()
    if not row:raise ValueError()
    if decision=='approved':
        member_id=db.execute('INSERT INTO members(label,kind,market,digest) VALUES(%s,%s,%s,%s) RETURNING id',(row['label']+' · #'+str(row['id']),row['kind'],row['market'],row['digest'])).fetchone()['id']
        db.execute("INSERT INTO bv_audit(actor,target,event,reason) VALUES(%s,%s,'invite',%s)",(user['id'],member_id,why))

def require_founder(user):
    if user['kind']!='founder' or user['market']!='GLOBAL':raise ValueError()
def admin_change(db,user,d):
    require_founder(user)
    if not user['secured'] or d.get('approve')!='yes':raise ValueError()
    op=d['op'];why=text(d,'reason',180)
    if len(why)<3:raise ValueError()
    token=None
    if op=='invite':
        role=d['role'];m=d['market']
        if role not in ('client','professional') or m not in REGIONS:raise ValueError()
        token=secrets.token_hex(16)
        row=db.execute('INSERT INTO members(label,kind,market,digest) VALUES(%s,%s,%s,%s) RETURNING id,label',(text(d,'label',60),role,m,digest(token))).fetchone()
    elif op in ('pause','resume'):
        row=db.execute("UPDATE members SET enabled=%s WHERE id=%s AND kind IN ('client','professional') AND enabled=%s RETURNING id,label",(op=='resume',num(d,'member'),op=='pause')).fetchone()
        if not row:raise ValueError()
        db.execute('DELETE FROM bv_sessions WHERE uid=%s',(row['id'],))
    else:raise ValueError()
    db.execute('INSERT INTO bv_audit(actor,target,event,reason) VALUES(%s,%s,%s,%s)',(user['id'],row['id'],op,why))
    return token
def founder(db,u,market):
    require_founder(u)
    if market and market not in REGIONS:raise ValueError()
    people=db.execute("SELECT id,label,kind,market,enabled,EXISTS(SELECT 1 FROM bv_auth WHERE uid=m.id) AS otp FROM members m WHERE kind IN ('client','professional') ORDER BY market,label").fetchall()
    jobs=db.execute("""SELECT p.id,p.title,p.city,p.budget,m.market,p.preferred,m.enabled,
        (SELECT count(*) FROM bids WHERE project_id=p.id) AS offers,
        (SELECT fee FROM bids WHERE id=p.preferred) AS fee
        FROM projects p JOIN members m ON p.owner_id=m.id ORDER BY p.id DESC""").fetchall()
    events=db.execute("""SELECT a.event,a.reason,a.created,m.label,m.market FROM bv_audit a JOIN members m ON m.id=a.target ORDER BY a.id DESC LIMIT 100""").fetchall()
    active={r['market'] for r in people if r['enabled']}
    def filtered(rows):return [r for r in rows if not market or r['market']==market]
    people,jobs,events=map(filtered,(people,jobs,events))
    def cells(values):
        return '<div class=cells>'+''.join(f'<div><small>{k}</small><strong>{v:,}</strong></div>' for k,v in values)+'</div>'
    result=ADMINCSS+'<header><div class=strip><b>BUILDVERSE &nbsp; / &nbsp; AASAA</b>'+form('logout','','Sign out')+'</div><h1>Founder dashboard</h1><small>Global pilot · '+str(len(active))+' markets with enabled accounts · '+str(len(REGIONS))+' countries and territories supported</small></header>'
    result+='<nav><a href="/">Worldwide</a><a href="#requests">Requests</a><a href="#people">Accounts</a><a href="#jobs">Projects</a><a href="#history">Activity</a></nav>'
    result+='<section><form method="get" action="/"><label>View market<select name="market"><option value="">All markets</option>'+options(market)+'</select></label><button>Apply filter</button></form><hr><h2>'+esc(NAMES.get(market,'Worldwide'))+'</h2>'
    result+=cells([('Enabled accounts',sum(p['enabled'] for p in people)),('Projects',len(jobs)),('Quotes',sum(j['offers'] for j in jobs)),('Preferred',sum(j['preferred'] is not None for j in jobs))])+'</section>'
    result+=pp_info()
    result+='<div class=tiles>'
    for m in sorted(({p['market'] for p in people}|{j['market'] for j in jobs}|({market} if market else set())),key=NAMES.get):
        jm=[j for j in jobs if j['market']==m];pm=[p for p in people if p['market']==m and p['enabled']]
        result+=f'<section><div class=strip><h3><a href="/?market={m}">{esc(NAMES[m])}</a></h3><span class=tag>{CASH[m]}</span></div>'
        result+=cells([('Clients',sum(p['kind']=='client' for p in pm)),('Professionals',sum(p['kind']=='professional' for p in pm)),('Projects',len(jm))])
        result+=f"<article>Project budgets · {CASH[m]} {sum(j['budget'] for j in jm):,}<br>Preferred fees · {CASH[m]} {sum(j['fee'] or 0 for j in jm):,}</article></section>"
    result+='</div><p class=muted>Markets without accounts have zero activity. Budget and quote amounts are estimates. No revenue or payments are recorded.</p>'
    result+=queue(db,u,market)
    result+='<section id=people><h2>Accounts</h2>'
    confirm='<label>Reason<input name=reason minlength=3 maxlength=180 required></label><label><input type=checkbox name=approve value=yes required> I confirm this access change.</label>'
    if not u['secured']:
        result+='<p>Viewing only. Set up an authenticator to manage access. Save the setup key privately before enabling OTP.</p>'+form('setup','','Set up authenticator OTP')
    else:
        result+='<span class=tag>OTP enabled</span><details><summary>+ Invite a member</summary>'+form('admin','<input type=hidden name=op value=invite>'+field('label','Unique display name','text',60)+'<label>Market<select name=market required><option value="">Choose country or territory</option>'+options(market)+'</select></label><label>Role<select name=role><option value=client>Client</option><option value=professional>Professional</option></select></label>'+confirm,'Generate private code')+'</details>'
    for p in people:
        op='pause' if p['enabled'] else 'resume'
        result+=f"""<article><div class=strip><strong dir=auto>{esc(p['label'])}</strong><span class="tag {'hold' if not p['enabled'] else ''}">{'Enabled' if p['enabled'] else 'Paused'}</span></div><small>{esc(NAMES[p['market']])} · {p['kind']} · OTP {'on' if p['otp'] else 'off'}</small>"""
        if u['secured']:
            result+='<details><summary>'+op.title()+' access</summary>'+form('admin',f"""<input type=hidden name=op value="{op}"><input type=hidden name=member value="{p['id']}">"""+confirm,op.title()+' and end sessions')+'</details>'
        result+='</article>'
    result+='</section><section id=jobs><h2>Project review</h2><small>Only the client can select a proposal.</small>'
    if not jobs:result+='<p>No project briefs yet.</p>'
    for j in jobs[:100]:
        status='Owner paused' if not j['enabled'] else 'Preferred quote chosen' if j['preferred'] else 'Awaiting review' if j['offers'] else 'Awaiting quotes'
        result+=f"""<article><strong dir=auto>#{j['id']} · {esc(j['title'])}</strong><br>{esc(j['city'])} · {esc(NAMES[j['market']])} · {CASH[j['market']]} {j['budget']:,}<br><small>{j['offers']} quotes · {status}</small></article>"""
    result+='</section><section id=history><h2>Access history</h2><small>Latest 100 global changes · UTC</small>'
    if not events:result+='<p>No matching changes.</p>'
    for r in events:
        result+=f"""<article>{esc(r['label'])} · {r['event']} · {r['market']}<br><small>{r['created'].strftime('%Y-%m-%d %H:%M')} · {esc(r['reason'])}</small></article>"""
    return result+'</section>'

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
        d['city']=text(d,'city',90)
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
    out='<header><b>Buildverse / '+esc(NAMES[country])+'</b><h1>'+('My projects' if client else 'Available projects')+'</h1>'+esc(u['label'])+' · '+cash+' · <a href="/">Refresh</a>'+form('logout','','Sign out')+'</header>'
    if client:
        choices=''.join(f'<option>{c}</option>' for c in CITIES.get(country,[]))
        out+='<section><details open><summary>New project</summary>'+form('project',field('title','Project title')+'<label>City<input required list="cities" name="city" maxlength="90" dir="auto"><datalist id="cities">'+choices+'</datalist></label>'+field('budget','Budget in '+cash,'number',999999999999)+'<label>Scope<textarea required name="scope" maxlength="1500"></textarea></label>','Post to this pilot market')+'</details></section>'
    rows=db.execute('SELECT p.* FROM projects p JOIN members m ON m.id=p.owner_id WHERE m.market=%s AND m.enabled AND (%s OR m.id=%s) ORDER BY p.id DESC LIMIT 100',(country,not client,u['id'])).fetchall()
    if not rows:out+='<section>No projects in this workspace yet.</section>'
    for p in rows:
        pid=p['id']
        out+=f"""<section><small>#{pid} · {esc(p['city'])} · {cash} {p['budget']:,}</small><h2 dir="auto">{esc(p['title'])}</h2><p dir="auto">{esc(p['scope'])}</p>"""
        bids=db.execute('SELECT b.*,m.label FROM bids b JOIN members m ON b.pro=m.id WHERE b.project_id=%s AND (%s OR b.pro=%s) ORDER BY fee',(pid,client,u['id'])).fetchall()
        for b in bids:
            out+=f"""<article>{esc(b['label'])} · {cash} {b['fee']:,} · {b['days']} days<p dir="auto">{esc(b['note'])}</p>"""
            if country=='IN':out+=breakdown(b['fee'])
            if p['preferred']==b['id']:out+='<strong>Preferred quote</strong>'
            elif client and not p['preferred']:
                out+=form('prefer',f"""<input type="hidden" name="bid" value="{b['id']}"><label><input type="checkbox" style="display:inline;width:auto" required name="approve" value="yes"> I reviewed this quote. Close bidding for this project.</label>""",'Confirm preference')
            out+='</article>'
        if p['preferred']:out+='<small>Bidding closed. Selecting a quote alone does not create a contract or charge.</small>'
        elif not client and not bids:
            if country=='IN':out+='<p>AASAA deducts 1.5% from your quoted fee. The client pays the quoted amount.</p>'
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
    return db.execute('SELECT id,label,kind,market FROM members WHERE enabled AND kind<>\'founder\' AND id=%s AND NOT EXISTS(SELECT 1 FROM bv_auth WHERE uid=members.id)',(int(uid),)).fetchone()
PAYER="professional"
def allocation(fee):
    gross=fee*100
    commission=(gross*150+5000)//10000
    if not 0<commission<gross:raise ValueError()
    return gross,commission,gross-commission
def inr(n):return f'₹{n//100:,}.{n%100:02d}'
def breakdown(fee):
    total,cut,net=allocation(fee)
    return f'<p>Client total {inr(total)} · Buildverse commission for AASAA (1.5%) {inr(cut)} · Professional {inr(net)}<br><small>Before taxes and payment processing costs.</small></p>'
def route_plan(db,u,pid):
    if u['market']!='IN' or u['kind']!='client':return
    row=db.execute("""SELECT b.fee,b.pro,b.id FROM projects p JOIN bids b ON b.id=p.preferred AND b.project_id=p.id
        JOIN members m ON m.id=b.pro WHERE p.id=%s AND p.owner_id=%s AND m.enabled AND m.kind='professional' AND m.market='IN'""",(pid,u['id'])).fetchone()
    if not row:return
    mode=os.getenv('BV_ROUTE_MODE','off')
    if mode not in ('test','live'):return
    key=os.getenv('RAZORPAY_KEY_ID','')
    secret=os.getenv('RAZORPAY_KEY_SECRET','')
    if not key.startswith('rzp_'+mode+'_') or not secret:return
    try:
        accounts=json.loads(os.environ['BV_ROUTE_'+mode.upper()+'_ACCOUNTS'])
        account=accounts[str(row['pro'])]
        if not re.fullmatch(r'acc_[a-zA-Z0-9]{14}',account):return
        if mode=='live':
            approved=json.loads(os.environ['BV_ROUTE_LIVE_ORDERS'])
            if approved[str(pid)]!=[u['id'],row['id'],row['pro'],row['fee'],account,150,PAYER]:return
    except (ValueError,KeyError,TypeError):return
    total,cut,net=allocation(row['fee'])
    tag=digest(json.dumps([mode,key,account,pid,row['id'],total,cut,net]))[:24]
    return mode,key,secret,account,total,net,tag,row['fee']
def route_ui(db,pid,plan):
    mode,key,secret,account,total,net,tag,fee=plan
    row=db.execute('SELECT * FROM bv_checkout WHERE project_id=%s',(pid,)).fetchone()
    hidden=f'<input type=hidden name=project value="{pid}"><input type=hidden name=plan value="{tag}">'
    label='Buildverse · Real payment' if mode=='live' else 'Buildverse · Sandbox only'
    if not row:
        return form('route',hidden+f'<label><input type=checkbox required name=approve value=yes>{label} · Create a Razorpay link for {inr(total)}. I reviewed the split above.</label>','Create payment link')
    if row['ref']!=tag or not row['url']:return '<p>Payment needs review. Do not retry.</p>'
    if row['state']=='paid':return f'<p>{label} · Payment verified. Professional settlement requires separate confirmation.</p>'
    return f'<a rel="noreferrer" href="{esc(row["url"])}">{label} · Pay {inr(total)}</a>'+form('routecheck',hidden,'Verify payment')
def route_checkout(db,u,d,path):
    pid=num(d,'project')
    if not db.execute('SELECT p.id FROM projects p WHERE p.id=%s AND p.owner_id=%s FOR UPDATE OF p',(pid,u['id'])).fetchone():raise ValueError()
    plan=route_plan(db,u,pid)
    if not plan or plan[6]!=d.get('plan'):raise ValueError()
    mode,key,secret,account,total,net,tag,fee=plan
    base='https://api.razorpay.com/v1/payment_links'
    headers={'Authorization':'Basic '+base64.b64encode((key+':'+secret).encode()).decode(),'Content-Type':'application/json'}
    row=db.execute('SELECT * FROM bv_checkout WHERE project_id=%s',(pid,)).fetchone()
    if path=='/route':
        if row or d.get('approve')!='yes':raise ValueError()
        db.execute('INSERT INTO bv_checkout(project_id,ref) VALUES(%s,%s)',(pid,tag))
        db.commit()
        transfer=dict(account=account,amount=net,currency='INR')
        payload=dict(reference_id=tag,amount=total,accept_partial=False,currency='INR',description=f'Buildverse {mode} project {pid}',options=dict(order=dict(transfers=[transfer])))
        v=api(base,json.dumps(payload).encode(),headers)
        url=v['short_url']
        host=urlsplit(url)
        if host.scheme!='https' or host.hostname not in ('rzp.io','rzp.co','rzp.to','razorpay.com') or host.username or host.port or '\\' in url:raise ValueError()
        if v['amount']!=total or v['currency']!='INR' or v['reference_id']!=tag or v['status']!='created' or v['accept_partial'] is not False or not re.fullmatch('plink_[A-Za-z0-9]+',v['id']):raise ValueError()
        db.execute("UPDATE bv_checkout SET external_id=%s,url=%s,state='pending' WHERE project_id=%s AND ref=%s",(v['id'],url,pid,tag))
    else:
        if not row or row['ref']!=tag or not row['external_id']:raise ValueError()
        v=api(base+'/'+row['external_id'],headers=headers)
        if v['id']!=row['external_id'] or v['currency']!='INR' or v['amount']!=total or v['amount_paid']!=total or v['reference_id']!=tag or v['status']!='paid':raise ValueError()
        db.execute("UPDATE bv_checkout SET state='paid' WHERE project_id=%s AND ref=%s",(pid,tag))

def provider(m):
    if m=='IN':
        k=os.getenv('RAZORPAY_KEY_ID','');s=os.getenv('RAZORPAY_KEY_SECRET','')
        if k.startswith('rzp_test_') and s:return ('https://api.razorpay.com/v1/payment_links',k+':'+s)
    elif m=='SA':
        k=os.getenv('MOYASAR_SECRET_KEY','')
        if k.startswith('sk_test_'):return ('https://api.moyasar.com/v1/invoices',k+':')
PP_BASE='https://api-preprod.phonepe.com/apis/pg-sandbox'
def pp_ready():
    return os.getenv('BV_PHONEPE_MODE')=='sandbox' and os.getenv('BV_ROUTE_MODE') not in ('test','live') and all(os.getenv('PHONEPE_UAT_'+n) for n in ('CLIENT_ID','CLIENT_SECRET','CLIENT_VERSION'))
def pp_info():
    status='Sandbox configured' if pp_ready() else 'Sandbox inactive'
    return '<section><h2>Buildverse Payments · PhonePe India</h2><p>'+status+' · Live payments off</p><small>1.5% professional commission shown for planning. No vendor settlement through this test checkout.</small></section>'
def pp_url(url):
    h=urlsplit(url)
    return h.scheme=='https' and h.netloc=='mercury-uat.phonepe.com' and h.path.startswith('/transact/') and not re.search(r'[\s\\]',url)
def pp_ui(db,pid):
    if not pp_ready():return pp_info()
    row=db.execute('SELECT * FROM bv_checkout WHERE project_id=%s',(pid,)).fetchone()
    hidden=f'<input type=hidden name=project value="{pid}">'
    if not row:
        return form('phonepe',hidden+'<label><input type=checkbox required name=approve value=yes>Test only. No charge or payout.</label>','Try PhonePe sandbox for Buildverse')
    if not row['ref'].startswith('PP'):return '<p>Another checkout already exists for this project.</p>'
    if row['state']=='paid':return '<p>Buildverse · PhonePe sandbox verified. No real payment or payout.</p>'
    link='<a class=btn rel="noreferrer" target="_blank" href="'+esc(row['url'])+'">Open PhonePe sandbox for Buildverse</a>' if row['url'] and pp_url(row['url']) else ''
    return link+'<p>Use test details only. Return here to check the result.</p>'+form('phonepecheck',hidden,'Check PhonePe test status')
def pp_checkout(db,u,d,path):
    if not pp_ready() or u['kind']!='client' or u['market']!='IN':raise ValueError()
    pid=num(d,'project')
    p=db.execute("""SELECT b.fee FROM projects p JOIN bids b ON p.preferred=b.id AND b.project_id=p.id
      JOIN members m ON b.pro=m.id WHERE p.id=%s AND p.owner_id=%s AND m.enabled AND m.kind='professional' AND m.market='IN' FOR UPDATE OF p""",(pid,u['id'])).fetchone()
    if not p:raise ValueError()
    total=allocation(p['fee'])[0]
    row=db.execute('SELECT * FROM bv_checkout WHERE project_id=%s',(pid,)).fetchone()
    create=path=='/phonepe'
    if create:
        if row or d.get('approve')!='yes':raise ValueError()
        ref='PP'+secrets.token_hex(11)
    else:
        if not row or not re.fullmatch('PP[a-f0-9]{22}',row['ref']) or row['state']=='paid':raise ValueError()
        ref=row['ref']
    creds={k:os.environ['PHONEPE_UAT_'+k.upper()] for k in ('client_id','client_secret','client_version')}
    token=api(PP_BASE+'/v1/oauth/token',urlencode(dict(creds,grant_type='client_credentials')).encode(),{'Content-Type':'application/x-www-form-urlencoded'})
    if token['token_type']!='O-Bearer' or not token['access_token']:raise ValueError()
    headers={'Authorization':'O-Bearer '+token['access_token'],'Content-Type':'application/json'}
    if create:
        db.execute('INSERT INTO bv_checkout(project_id,ref) VALUES(%s,%s)',(pid,ref))
        db.commit()
        payload=dict(merchantOrderId=ref,amount=total,paymentFlow=dict(type='PG_CHECKOUT',message='Buildverse test project '+str(pid),merchantUrls=dict(redirectUrl=ORIGIN+'/phonepe-return')))
        v=api(PP_BASE+'/checkout/v2/pay',json.dumps(payload).encode(),headers)
        if v['state']!='PENDING' or not pp_url(v['redirectUrl']) or not v['orderId']:raise ValueError()
        db.execute("UPDATE bv_checkout SET external_id=%s,url=%s,state='pending' WHERE project_id=%s AND ref=%s",(v['orderId'],v['redirectUrl'],pid,ref))
        return
    v=api(PP_BASE+'/checkout/v2/order/'+ref+'/status?details=false',headers=headers)
    if not v['orderId'] or (row['external_id'] and row['external_id']!=v['orderId']) or v['amount']!=total or v.get('currency','INR')!='INR' or v.get('merchantOrderId',ref)!=ref:raise ValueError()
    if v['state']=='PENDING':return 'Still pending. Check again later.'
    if v['state']=='FAILED':
        db.execute("DELETE FROM bv_checkout WHERE project_id=%s AND ref=%s AND state<>'paid'",(pid,ref))
        return 'Test payment failed. You may start a fresh test.'
    if v['state']!='COMPLETED' or not any(t.get('state')=='COMPLETED' and t.get('amount')==total and t.get('transactionId') for t in v.get('paymentDetails',[])):raise ValueError()
    db.execute("UPDATE bv_checkout SET state='paid',external_id=%s,url=NULL WHERE project_id=%s AND ref=%s",(v['orderId'],pid,ref))
    return 'Buildverse · PhonePe sandbox verified. No money moved.'

def pay_ui(db,u,p):
    if u['market']=='IN':
        if pp_ready():return pp_ui(db,p['id'])
        plan=route_plan(db,u,p['id'])
        if plan:return route_ui(db,p['id'],plan)
        if os.getenv('BV_ROUTE_MODE') or not provider('IN'):return pp_info()
    if not provider(u['market']):return '<p>Sandbox checkout is not configured.</p>'
    row=db.execute('SELECT * FROM bv_checkout WHERE project_id=%s',(p['id'],)).fetchone()
    hidden='<input type="hidden" name="project" value="%d">'%p['id']
    if row and row['ref'].startswith('PP'):return pp_info()
    if not row:return form('checkout',hidden+'<label><input type="checkbox" name="approve" value="yes" required> Create a test invoice for the preferred fee. Use test details only.</label>','Create sandbox checkout')
    if row['state']=='paid':return '<p>Sandbox payment verified. No real funds moved.</p>'
    if not row['url']:return '<p>Pending provider review. Do not retry.</p>'
    return '<a rel="noreferrer" href="'+esc(row['url'])+'">Open sandbox checkout</a>'+form('check',hidden,'Verify sandbox payment')
def checkout(db,u,d,path):
    if u['market']=='IN' and (os.getenv('BV_ROUTE_MODE') or pp_ready()):raise ValueError()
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
        if not r or r['ref'].startswith('PP') or not r['external_id']:raise ValueError()
        v=api(base+'/'+r['external_id'],headers=headers)
        if v['id']!=r['external_id'] or v['currency']!=CASH[m] or v['amount']!=amount or v['status']!='paid':raise ValueError()
        if m=='IN' and (v['amount_paid']!=amount or v['reference_id']!=r['ref']):raise ValueError()
        db.execute("UPDATE bv_checkout SET state='paid' WHERE project_id=%s",(pid,))

WORDS={'Buildverse': ('بلڈورس', 'بيلدڤيرس'), 'عالمی تعمیراتی نیٹ ورک': ('عالمی تعمیراتی نیٹ ورک', 'شبكة عالمية للبناء والتصميم'), 'اپنی ٹیم چنیں۔': ('اپنی ٹیم چنیں۔', 'اختر فريقك.'), 'تعمیر شروع کریں۔': ('تعمیر شروع کریں۔', 'ابدأ البناء.'), 'اپنی ضرورت بتائیں، ماہرین کی پیشکشیں دیکھیں اور اپنے بجٹ کے مطابق فیصلہ کریں۔': ('اپنی ضرورت بتائیں، ماہرین کی پیشکشیں دیکھیں اور اپنے بجٹ کے مطابق فیصلہ کریں۔', 'صف مشروعك وقارن عروض المختصين واختر ما يناسب ميزانيتك.'), 'منصوبہ شروع کریں': ('منصوبہ شروع کریں', 'ابدأ مشروعك'), 'خدمات پیش کریں': ('خدمات پیش کریں', 'قدّم خدماتك'), 'گھمائیں': ('گھمائیں', 'تدوير'), 'منزلیں الگ کریں': ('منزلیں الگ کریں', 'فصل الطوابق'), 'رات': ('رات', 'ليل'), 'آپ کو کیا درکار ہے؟': ('آپ کو کیا درکار ہے؟', 'ما الخدمة التي تحتاجها؟'), '۲۴۹ ممالک اور علاقے': ('۲۴۹ ممالک اور علاقے', '٢٤٩ دولة ومنطقة'), 'کام کیسے ہوگا؟': ('کام کیسے ہوگا؟', 'كيف يعمل الموقع؟'), 'اندراج': ('اندراج', 'التسجيل'), 'اپنا کردار اور ملک منتخب کریں۔ نجی کوڈ محفوظ رکھیں اور منظوری دیکھنے کے لیے اسے استعمال کریں۔': ('اپنا کردار اور ملک منتخب کریں۔ نجی کوڈ محفوظ رکھیں اور منظوری دیکھنے کے لیے اسے استعمال کریں۔', 'اختر دورك وبلدك واحتفظ برمزك الخاص لمتابعة طلبك.'), 'کام کی تفصیل': ('کام کی تفصیل', 'تفاصيل المشروع'), 'منظوری کے بعد کلائنٹ کام کی تفصیل، شہر اور بجٹ درج کرتا ہے۔': ('منظوری کے بعد کلائنٹ کام کی تفصیل، شہر اور بجٹ درج کرتا ہے۔', 'بعد الموافقة يضيف العميل نطاق العمل والمدينة والميزانية.'), 'پیشکش کا انتخاب': ('پیشکش کا انتخاب', 'اختيار العرض'), 'ماہرین فیس اور مدت بتاتے ہیں۔ کلائنٹ پیشکشوں کا موازنہ کر کے انتخاب کرتا ہے۔': ('ماہرین فیس اور مدت بتاتے ہیں۔ کلائنٹ پیشکشوں کا موازنہ کر کے انتخاب کرتا ہے۔', 'يحدد المختصون الأتعاب والمدة، ويقارن العميل العروض ويختار الأنسب.'), 'بلڈورس · آسا پرائیویٹ لمیٹڈ': ('بلڈورس · آسا پرائیویٹ لمیٹڈ', 'بيلدڤيرس · آسا الخاصة المحدودة'), 'Architecture': ('فنِ تعمیر', 'التصميم المعماري'), 'Interiors': ('اندرونی آرائش', 'التصميم الداخلي'), 'Engineering': ('انجینئرنگ', 'الهندسة'), 'BIM and CAD': ('ڈیجیٹل نقشے', 'النمذجة والرسم'), 'Construction': ('تعمیرات', 'البناء'), 'Cost planning': ('لاگت کا تخمینہ', 'تقدير التكلفة'), 'Homes, offices and space planning': ('گھروں اور دفاتر کے نقشے', 'مخططات المنازل والمكاتب'), 'Layouts, finishes and furniture': ('فرنیچر، رنگ اور سجاوٹ', 'الأثاث والتشطيبات'), 'Structures and building services': ('ڈھانچہ اور عمارت کے نظام', 'الهياكل وأنظمة المباني'), 'Models, drawings and coordination': ('سہ جہتی ماڈل اور فنی خاکے', 'نماذج ثلاثية الأبعاد ورسومات فنية'), 'Site work and specialist trades': ('تعمیراتی کام اور ہنرمند', 'أعمال الموقع والحرف'), 'Quantity takeoffs and estimates': ('سامان کی مقدار اور بجٹ', 'حصر الكميات والميزانية'), 'Register': ('اندراج', 'التسجيل'), 'Sign in': ('داخل ہوں', 'تسجيل الدخول'), 'Services': ('خدمات', 'الخدمات'), 'Guide': ('طریقۂ کار', 'كيف نعمل'), 'Founder sign-in': ('بانی کا داخلہ', 'دخول المؤسس'), 'Buildverse Payments': ('بلڈورس کی ادائیگیاں', 'مدفوعات بيلدڤيرس'), 'Member sign-in': ('رکن کا داخلہ', 'دخول الأعضاء'), 'Founder dashboard': ('بانی کا انتظامی صفحہ', 'لوحة المؤسس'), 'Buildverse / Global pilot 2.5': ('بلڈورس · آزمائشی مرحلہ', 'بيلدڤيرس · إصدار تجريبي'), 'Use your separate founder code. Leave OTP blank until setup.': ('بانی کا مخصوص کوڈ درج کریں۔ تصدیق فعال نہیں کی تو دوسرا خانہ خالی رکھیں۔', 'أدخل رمز المؤسس واترك رمز التحقق فارغًا إن لم تفعّله.'), 'Use your private code to check approval or open your workspace.': ('درخواست کی حالت دیکھنے یا اپنا کھاتہ کھولنے کے لیے نجی کوڈ لکھیں۔', 'أدخل رمزك الخاص لمتابعة الطلب أو فتح مساحة العمل.'), 'Private access code': ('نجی کوڈ', 'رمز الدخول الخاص'), 'Authenticator code (if enabled)': ('تصدیقی کوڈ، اگر فعال ہے', 'رمز التحقق إن كان مفعّلًا'), 'Open workspace': ('کھاتہ کھولیں', 'فتح مساحة العمل'), 'Request pilot access': ('شمولیت کی درخواست', 'طلب الانضمام'), 'Use a test alias. Leave out contact, identity and financial information. No payment is required.': ('آزمائشی نام استعمال کریں۔ رابطے، شناخت یا بینک کی معلومات نہ دیں۔ اندراج مفت ہے۔', 'استخدم اسمًا تجريبيًا ولا تدخل بيانات الاتصال أو الهوية أو البنك. التسجيل مجاني.'), 'Role': ('آپ کا کردار', 'دورك'), 'Client · Post a project': ('کلائنٹ · منصوبہ پیش کریں', 'عميل · انشر مشروعًا'), 'Professional · Offer services': ('ماہر · خدمات پیش کریں', 'مختص · قدّم خدماتك'), 'Public alias': ('ظاہری نام', 'الاسم المستعار'), 'Market': ('ملک یا علاقہ', 'الدولة أو المنطقة'), 'Choose a country or territory': ('ملک یا علاقہ چنیں', 'اختر الدولة أو المنطقة'), 'City': ('شہر', 'المدينة'), 'Main service': ('بنیادی خدمت', 'الخدمة الرئيسية'), 'I agree to store these pilot details in Singapore for account review. I understand that members may see my alias on quotes.': ('میں کھاتے کے جائزے کے لیے آزمائشی معلومات سنگاپور میں محفوظ کرنے پر رضامند ہوں۔ ارکان پیشکش پر میرا ظاہری نام دیکھ سکتے ہیں۔', 'أوافق على تخزين بيانات التجربة في سنغافورة لمراجعة الحساب وأفهم أن الأعضاء قد يرون اسمي المستعار على العروض.'), 'Submit for review': ('درخواست بھیجیں', 'إرسال الطلب'), 'Check an existing application': ('اپنی درخواست کی حالت دیکھیں', 'متابعة طلب سابق'), 'Check application status': ('درخواست کی حالت دیکھیں', 'متابعة الطلب'), 'Awaiting founder approval. Save this private code now. It is shown only once and will become your sign-in code if approved.': ('بانی کی منظوری باقی ہے۔ نجی کوڈ ابھی محفوظ کریں، یہ صرف ایک بار دکھایا جائے گا۔ منظوری کے بعد اسی سے داخل ہوں۔', 'بانتظار موافقة المؤسس. احفظ هذا الرمز الآن فهو يظهر مرة واحدة فقط ويصبح رمز دخولك بعد الموافقة.'), 'Awaiting founder approval': ('بانی کی منظوری باقی ہے', 'بانتظار موافقة المؤسس'), 'Application declined': ('درخواست مسترد ہوئی', 'رُفض الطلب'), 'Return to sign in': ('واپس جائیں', 'العودة للدخول'), 'Login not accepted. Check the access code and OTP.': ('نجی کوڈ اور تصدیقی کوڈ دوبارہ دیکھیں۔', 'تحقق من رمز الدخول ورمز التحقق.'), 'Return': ('واپس جائیں', 'عودة'), 'Check the details and project status.': ('تفصیلات اور منصوبے کی حالت دوبارہ دیکھیں۔', 'تحقق من التفاصيل وحالة المشروع.'), 'Global pilot · Singapore database · Test data only · No real payments': ('آزمائشی مرحلہ · معلومات سنگاپور میں محفوظ ہیں · صرف آزمائشی معلومات دیں · حقیقی ادائیگیاں بند ہیں', 'نسخة تجريبية · البيانات محفوظة في سنغافورة · بيانات تجريبية فقط · الدفع الفعلي متوقف'), 'My projects': ('میرے منصوبے', 'مشاريعي'), 'Available projects': ('دستیاب منصوبے', 'المشاريع المتاحة'), 'Refresh': ('تازہ کریں', 'تحديث'), 'Sign out': ('باہر نکلیں', 'تسجيل الخروج'), 'New project': ('نیا منصوبہ', 'مشروع جديد'), 'Project title': ('منصوبے کا نام', 'اسم المشروع'), 'Scope': ('کام کی تفصیل', 'نطاق العمل'), 'Post to this pilot market': ('منصوبہ شائع کریں', 'نشر المشروع'), 'No projects in this workspace yet.': ('ابھی کوئی منصوبہ موجود نہیں ہے۔', 'لا توجد مشاريع بعد.'), 'Waiting for quotes': ('پیشکشوں کا انتظار ہے', 'بانتظار العروض'), 'Preferred quote': ('منتخب پیشکش', 'العرض المختار'), 'I reviewed this quote. Close bidding for this project.': ('میں نے پیشکش دیکھ لی ہے۔ مزید پیشکشیں بند کریں۔', 'راجعت العرض وأوافق على إغلاق التقديم.'), 'Confirm preference': ('انتخاب کی تصدیق کریں', 'تأكيد الاختيار'), 'Days': ('دن', 'الأيام'), 'Deliverables': ('کیا فراہم کریں گے؟', 'ما الذي ستسلّمه؟'), 'Submit one final quote': ('حتمی پیشکش بھیجیں', 'أرسل العرض النهائي'), 'Set up authenticator OTP': ('دو مرحلوں والی تصدیق فعال کریں', 'تفعيل التحقق بخطوتين'), 'AASAA deducts 1.5% from your quoted fee. The client pays the quoted amount.': ('آسا آپ کی فیس سے ۱٫۵٪ کاٹے گی۔ کلائنٹ وہی رقم دے گا جو آپ نے لکھی ہے۔', 'تخصم آسا ١٫٥٪ من أتعابك ويدفع العميل قيمة العرض نفسها.'), 'Bidding closed. Selecting a quote alone does not create a contract or charge.': ('پیشکشیں بند ہیں۔ صرف انتخاب سے معاہدہ یا ادائیگی نہیں ہوتی۔', 'أُغلق التقديم. اختيار العرض وحده لا ينشئ عقدًا أو دفعة.'), 'BUILDVERSE / INDIA': ('بلڈورس · بھارت', 'بيلدڤيرس · الهند'), 'Buildverse is operated by AASAA Private Limited.': ('بلڈورس کا انتظام آسا پرائیویٹ لمیٹڈ سنبھالتی ہے۔', 'تدير بيلدڤيرس شركة آسا الخاصة المحدودة.'), 'How quotes work': ('پیشکش کیسے کام کرتی ہے؟', 'كيف تعمل العروض؟'), 'Clients post project briefs and professionals submit quotes. Selecting a quote closes bidding. It does not charge the client or create a contract.': ('کلائنٹ کام بتاتا ہے اور ماہرین پیشکشیں دیتے ہیں۔ انتخاب کے بعد مزید پیشکشیں بند ہو جاتی ہیں۔ اس سے رقم نہیں کٹتی اور معاہدہ نہیں بنتا۔', 'ينشر العميل مشروعه ويقدّم المختصون عروضهم. اختيار عرض يغلق التقديم دون دفع أو عقد.'), 'Commission example': ('کمیشن کی مثال', 'مثال للعمولة'), 'The 1.5% commission comes out of the professional’s quote. The client pays no added commission.': ('ماہر کی فیس سے ڈیڑھ فیصد کمیشن کٹے گا۔ کلائنٹ سے اضافی کمیشن نہیں لیا جائے گا۔', 'تُخصم عمولة ١٫٥٪ من أتعاب المختص دون زيادة على العميل.'), 'Before taxes and payment processing costs.': ('ٹیکس اور ادائیگی کے اخراجات سے پہلے۔', 'قبل الضرائب ورسوم الدفع.'), 'Buildverse Payments · PhonePe India': ('بلڈورس · فون پے بھارت', 'بيلدڤيرس · فون بي الهند'), 'Sandbox inactive · Live payments off': ('آزمائشی نظام غیر فعال ہے اور اصل ادائیگیاں بند ہیں', 'نظام الاختبار غير مفعّل والدفع الحقيقي متوقف'), '1.5% professional commission shown for planning. No vendor settlement through this test checkout.': ('ڈیڑھ فیصد کمیشن صرف تخمینے کے لیے دکھایا گیا ہے۔ آزمائش میں کوئی رقم منتقل نہیں ہوتی۔', 'عمولة ١٫٥٪ للتقدير فقط ولا يتم تحويل أي مبلغ في الاختبار.'), 'Testing and refunds': ('آزمائش اور رقم کی واپسی', 'الاختبار والاسترداد'), 'PhonePe checkout is for testing only. No funds are collected, so no refunds or payouts arise from these tests. Do not send money to a personal UPI ID or scan a QR code to activate a pilot account.': ('فون پے صرف آزمائش کے لیے ہے۔ رقم وصول نہیں ہوتی اس لیے واپسی یا منتقلی بھی نہیں ہوتی۔ کھاتہ کھولنے کے لیے کسی کو رقم نہ بھیجیں اور کوئی کوڈ اسکین نہ کریں۔', 'الدفع تجريبي فقط، فلا تحصيل أو استرداد أو تحويل. لا ترسل مالًا ولا تمسح رمزًا لتفعيل الحساب.'), 'Worldwide': ('دنیا بھر میں', 'حول العالم'), 'Requests': ('درخواستیں', 'الطلبات'), 'Accounts': ('کھاتے', 'الحسابات'), 'Projects': ('منصوبے', 'المشاريع'), 'Activity': ('سرگرمیاں', 'النشاط'), 'View market': ('علاقہ دیکھیں', 'عرض المنطقة'), 'All markets': ('تمام علاقے', 'كل المناطق'), 'Apply filter': ('انتخاب دکھائیں', 'تطبيق'), 'Clients': ('کلائنٹ', 'العملاء'), 'Professionals': ('ماہرین', 'المختصون'), 'Enabled accounts': ('فعال کھاتے', 'الحسابات النشطة'), 'Quotes': ('پیشکشیں', 'العروض'), 'Preferred': ('منتخب', 'المختارة'), 'Project review': ('منصوبوں کا جائزہ', 'مراجعة المشاريع'), 'Access history': ('رسائی کی تاریخ', 'سجل الدخول'), 'Approve': ('منظور کریں', 'موافقة'), 'Decline': ('مسترد کریں', 'رفض'), 'Decision': ('فیصلہ', 'القرار'), 'Internal reason': ('اندرونی وجہ', 'السبب الداخلي'), 'Confirm decision': ('فیصلے کی تصدیق', 'تأكيد القرار'), 'Record decision': ('فیصلہ محفوظ کریں', 'حفظ القرار'), 'Continue with Google': ('گوگل سے داخل ہوں', 'الدخول عبر جوجل'), 'Reason': ('وجہ', 'السبب'), 'Enabled': ('فعال', 'نشط'), 'Paused': ('معطل', 'موقوف'), 'Pause access': ('رسائی روکیں', 'إيقاف الدخول'), 'Resume access': ('رسائی بحال کریں', 'استعادة الدخول'), 'Choose a decision': ('فیصلہ منتخب کریں', 'اختر القرار'), 'Only the client can select a proposal.': ('صرف کلائنٹ پیشکش چن سکتا ہے۔', 'العميل وحده يختار العرض.'), 'No project briefs yet.': ('ابھی کوئی منصوبہ نہیں ہے۔', 'لا توجد مشاريع بعد.'), 'No matching changes.': ('کوئی تبدیلی نہیں ملی۔', 'لا توجد تغييرات مطابقة.'), 'I confirm this access change.': ('میں تبدیلی کی تصدیق کرتا ہوں۔', 'أؤكد تعديل الصلاحية.'), 'Self-reported pilot profiles. Check each request before granting access.': ('یہ معلومات درخواست گزار نے دی ہیں۔ رسائی دینے سے پہلے جانچ لیں۔', 'راجع البيانات التي قدّمها المتقدم قبل منحه الصلاحية.'), 'Session expired.': ('نشست ختم ہو گئی۔', 'انتهت الجلسة.'), 'Service unavailable.': ('سروس دستیاب نہیں ہے۔', 'الخدمة غير متاحة.'), 'Retry': ('دوبارہ کوشش کریں', 'إعادة المحاولة'), 'Markets without accounts have zero activity. Budget and quote amounts are estimates. No revenue or payments are recorded.': ('بجٹ اور پیشکشیں تخمینے ہیں۔ آمدنی یا ادائیگیاں درج نہیں ہوئیں۔', 'الميزانيات والعروض تقديرية. لا توجد إيرادات أو مدفوعات مسجلة.'), 'Viewing only. Set up an authenticator to manage access. Save the setup key privately before enabling OTP.': ('رسائی کے انتظام کے لیے تصدیقی ایپ فعال کریں۔ پہلے خفیہ کلید محفوظ کر لیں۔', 'فعّل تطبيق المصادقة لإدارة الوصول. احفظ مفتاح الإعداد بأمان قبل التفعيل.'), 'Choose country or territory': ('ملک یا علاقہ چنیں', 'اختر الدولة أو المنطقة'), 'OTP enabled': ('تصدیق فعال ہے', 'التحقق مفعّل'), '+ Invite a member': ('رکن کو دعوت دیں', 'دعوة عضو'), 'Unique display name': ('منفرد ظاہری نام', 'اسم عرض فريد'), 'Client': ('کلائنٹ', 'عميل'), 'Professional': ('ماہر', 'مختص'), 'Pause and end sessions': ('رسائی روکیں اور نشستیں ختم کریں', 'إيقاف الدخول وإنهاء الجلسات'), 'Resume and end sessions': ('رسائی بحال اور پرانی نشستیں ختم کریں', 'استعادة الدخول وإنهاء الجلسات'), 'Latest 100 global changes · UTC': ('تازہ ترین ۱۰۰ تبدیلیاں · عالمی وقت', 'آخر ١٠٠ تغيير بالتوقيت العالمي'), 'Private member code': ('رکن کا نجی کوڈ', 'رمز العضو الخاص'), 'Not found': ('صفحہ نہیں ملا', 'الصفحة غير موجودة'), 'Applications are temporarily at capacity. Please try again in an hour.': ('فی الحال مزید درخواستوں کی گنجائش نہیں۔ ایک گھنٹے بعد کوشش کریں۔', 'بلغنا الحد المؤقت للطلبات. حاول بعد ساعة.')}
REGION_NAMES={"ur":{"AW":"اروبا","AF":"افغانستان","AO":"انگولا","AI":"انگوئیلا","AX":"آلینڈ آئلینڈز","AL":"البانیہ","AD":"انڈورا","AE":"متحدہ عرب امارات","AR":"ارجنٹینا","AM":"آرمینیا","AS":"امریکی ساموآ","AQ":"انٹارکٹیکا","TF":"فرانسیسی جنوبی خطے","AG":"انٹیگوا اور باربودا","AU":"آسٹریلیا","AT":"آسٹریا","AZ":"آذربائیجان","BI":"برونڈی","BE":"بیلجیم","BJ":"بینن","BQ":"کریبیائی نیدرلینڈز","BF":"برکینا فاسو","BD":"بنگلہ دیش","BG":"بلغاریہ","BH":"بحرین","BS":"بہاماس","BA":"بوسنیا اور ہرزیگووینا","BL":"سینٹ برتھلیمی","BY":"بیلاروس","BZ":"بیلائز","BM":"برمودا","BO":"بولیویا","BR":"برازیل","BB":"بارباڈوس","BN":"برونائی","BT":"بھوٹان","BV":"بؤویٹ آئلینڈ","BW":"بوتسوانا","CF":"وسط افریقی جمہوریہ","CA":"کینیڈا","CC":"کوکوس (کیلنگ) جزائر","CH":"سوئٹزر لینڈ","CL":"چلی","CN":"چین","CI":"کوٹ ڈی آئیوری","CM":"کیمرون","CD":"کانگو - کنشاسا","CG":"کانگو - برازاویلے","CK":"کک آئلینڈز","CO":"کولمبیا","KM":"کوموروس","CV":"کیپ ورڈی","CR":"کوسٹا ریکا","CU":"کیوبا","CW":"کیوراکاؤ","CX":"جزیرہ کرسمس","KY":"کیمین آئلینڈز","CY":"قبرص","CZ":"چیکیا","DE":"جرمنی","DJ":"جبوتی","DM":"ڈومنیکا","DK":"ڈنمارک","DO":"جمہوریہ ڈومينيکن","DZ":"الجیریا","EC":"ایکواڈور","EG":"مصر","ER":"اریٹیریا","EH":"مغربی صحارا","ES":"ہسپانیہ","EE":"اسٹونیا","ET":"ایتھوپیا","FI":"فن لینڈ","FJ":"فجی","FK":"فاکلینڈ جزائر","FR":"فرانس","FO":"جزائر فارو","FM":"مائکرونیشیا","GA":"گیبون","GB":"سلطنت متحدہ","GE":"جارجیا","GG":"گوئرنسی","GH":"گھانا","GI":"جبل الطارق","GN":"گنی","GP":"گواڈیلوپ","GM":"گیمبیا","GW":"گنی بساؤ","GQ":"استوائی گیانا","GR":"یونان","GD":"گریناڈا","GL":"گرین لینڈ","GT":"گواٹے مالا","GF":"فرینچ گیانا","GU":"گوام","GY":"گیانا","HK":"ہانگ کانگ SAR چین","HM":"ہیرڈ جزیرہ و میکڈولینڈ جزائر","HN":"ہونڈاروس","HR":"کروشیا","HT":"ہیٹی","HU":"ہنگری","ID":"انڈونیشیا","IM":"آئل آف مین","IN":"بھارت","IO":"برطانوی بحر ہند کا علاقہ","IE":"آئرلینڈ","IR":"ایران","IQ":"عراق","IS":"آئس لینڈ","IL":"اسرائیل","IT":"اٹلی","JM":"جمائیکا","JE":"جرسی","JO":"اردن","JP":"جاپان","KZ":"قزاخستان","KE":"کینیا","KG":"کرغزستان","KH":"کمبوڈیا","KI":"کریباتی","KN":"سینٹ کٹس اور نیویس","KR":"جنوبی کوریا","KW":"کویت","LA":"لاؤس","LB":"لبنان","LR":"لائبیریا","LY":"لیبیا","LC":"سینٹ لوسیا","LI":"لیشٹنسٹائن","LK":"سری لنکا","LS":"لیسوتھو","LT":"لیتھونیا","LU":"لکسمبرگ","LV":"لٹویا","MO":"مکاؤ SAR چین","MF":"سینٹ مارٹن","MA":"مراکش","MC":"موناکو","MD":"مالدووا","MG":"مڈغاسکر","MV":"مالدیپ","MX":"میکسیکو","MH":"مارشل آئلینڈز","MK":"شمالی مقدونیہ","ML":"مالی","MT":"مالٹا","MM":"میانمار (برما)","ME":"مونٹے نیگرو","MN":"منگولیا","MP":"شمالی ماریانا آئلینڈز","MZ":"موزمبیق","MR":"موریطانیہ","MS":"مونٹسیراٹ","MQ":"مارٹینک","MU":"ماریشس","MW":"ملاوی","MY":"ملائشیا","YT":"مایوٹ","NA":"نامیبیا","NC":"نیو کلیڈونیا","NE":"نائجر","NF":"نارفوک آئلینڈ","NG":"نائجیریا","NI":"نکاراگووا","NU":"نیئو","NL":"نیدر لینڈز","NO":"ناروے","NP":"نیپال","NR":"نؤرو","NZ":"نیوزی لینڈ","OM":"عمان","PK":"پاکستان","PA":"پانامہ","PN":"پٹکائرن جزائر","PE":"پیرو","PH":"فلپائن","PW":"پلاؤ","PG":"پاپوآ نیو گنی","PL":"پولینڈ","PR":"پیورٹو ریکو","KP":"شمالی کوریا","PT":"پرتگال","PY":"پیراگوئے","PS":"فلسطینی خطے","PF":"فرانسیسی پولینیشیا","QA":"قطر","RE":"ری یونین","RO":"رومانیہ","RU":"روس","RW":"روانڈا","SA":"سعودی عرب","SD":"سوڈان","SN":"سینیگل","SG":"سنگاپور","GS":"جنوبی جارجیا اور جنوبی سینڈوچ جزائر","SH":"سینٹ ہیلینا","SJ":"سوالبرڈ اور جان ماین","SB":"سولومن آئلینڈز","SL":"سیرالیون","SV":"ال سلواڈور","SM":"سان مارینو","SO":"صومالیہ","PM":"سینٹ پیئر اور میکلیئون","RS":"سربیا","SS":"جنوبی سوڈان","ST":"ساؤ ٹومے اور پرنسپے","SR":"سورینام","SK":"سلوواکیہ","SI":"سلووینیا","SE":"سویڈن","SZ":"سواتنی","SX":"سنٹ مارٹن","SC":"سشلیز","SY":"شام","TC":"ٹرکس اور کیکوس جزائر","TD":"چاڈ","TG":"ٹوگو","TH":"تھائی لینڈ","TJ":"تاجکستان","TK":"ٹوکیلاؤ","TM":"ترکمانستان","TL":"تیمور لیسٹ","TO":"ٹونگا","TT":"ترینیداد اور ٹوباگو","TN":"تونس","TR":"ترکیہ","TV":"ٹووالو","TW":"تائیوان","TZ":"تنزانیہ","UG":"یوگنڈا","UA":"یوکرین","UM":"امریکہ سے باہر کے چھوٹے جزائز","UY":"یوروگوئے","US":"ریاست ہائے متحدہ امریکہ","UZ":"ازبکستان","VA":"ویٹیکن سٹی","VC":"سینٹ ونسنٹ اور گرینیڈائنز","VE":"وینزوئیلا","VG":"برٹش ورجن آئلینڈز","VI":"امریکی ورجن آئلینڈز","VN":"ویتنام","VU":"وینوآٹو","WF":"ویلیز اور فیوٹیونا","WS":"ساموآ","YE":"یمن","ZA":"جنوبی افریقہ","ZM":"زامبیا","ZW":"زمبابوے"},"ar":{"AW":"أروبا","AF":"أفغانستان","AO":"أنغولا","AI":"أنغويلا","AX":"جزر آلاند","AL":"ألبانيا","AD":"أندورا","AE":"الإمارات العربية المتحدة","AR":"الأرجنتين","AM":"أرمينيا","AS":"ساموا الأمريكية","AQ":"أنتاركتيكا","TF":"الأقاليم الجنوبية الفرنسية","AG":"أنتيغوا وبربودا","AU":"أستراليا","AT":"النمسا","AZ":"أذربيجان","BI":"بوروندي","BE":"بلجيكا","BJ":"بنين","BQ":"هولندا الكاريبية","BF":"بوركينا فاسو","BD":"بنغلاديش","BG":"بلغاريا","BH":"البحرين","BS":"جزر البهاما","BA":"البوسنة والهرسك","BL":"سان بارتليمي","BY":"بيلاروس","BZ":"بليز","BM":"برمودا","BO":"بوليفيا","BR":"البرازيل","BB":"بربادوس","BN":"بروناي","BT":"بوتان","BV":"جزيرة بوفيه","BW":"بوتسوانا","CF":"جمهورية أفريقيا الوسطى","CA":"كندا","CC":"جزر كوكوس (كيلينغ)","CH":"سويسرا","CL":"تشيلي","CN":"الصين","CI":"ساحل العاج","CM":"الكاميرون","CD":"الكونغو - كينشاسا","CG":"الكونغو - برازافيل","CK":"جزر كوك","CO":"كولومبيا","KM":"جزر القمر","CV":"الرأس الأخضر","CR":"كوستاريكا","CU":"كوبا","CW":"كوراساو","CX":"جزيرة كريسماس","KY":"جزر كايمان","CY":"قبرص","CZ":"التشيك","DE":"ألمانيا","DJ":"جيبوتي","DM":"دومينيكا","DK":"الدانمرك","DO":"جمهورية الدومينيكان","DZ":"الجزائر","EC":"الإكوادور","EG":"مصر","ER":"إريتريا","EH":"الصحراء الغربية","ES":"إسبانيا","EE":"إستونيا","ET":"إثيوبيا","FI":"فنلندا","FJ":"فيجي","FK":"جزر فوكلاند","FR":"فرنسا","FO":"جزر فارو","FM":"ميكرونيزيا","GA":"الغابون","GB":"المملكة المتحدة","GE":"جورجيا","GG":"غيرنزي","GH":"غانا","GI":"جبل طارق","GN":"غينيا","GP":"غوادلوب","GM":"غامبيا","GW":"غينيا بيساو","GQ":"غينيا الاستوائية","GR":"اليونان","GD":"غرينادا","GL":"غرينلاند","GT":"غواتيمالا","GF":"غويانا الفرنسية","GU":"غوام","GY":"غيانا","HK":"هونغ كونغ الصينية (منطقة إدارية خاصة)","HM":"جزيرة هيرد وجزر ماكدونالد","HN":"هندوراس","HR":"كرواتيا","HT":"هايتي","HU":"هنغاريا","ID":"إندونيسيا","IM":"جزيرة مان","IN":"الهند","IO":"الإقليم البريطاني في المحيط الهندي","IE":"أيرلندا","IR":"إيران","IQ":"العراق","IS":"آيسلندا","IL":"إسرائيل","IT":"إيطاليا","JM":"جامايكا","JE":"جيرسي","JO":"الأردن","JP":"اليابان","KZ":"كازاخستان","KE":"كينيا","KG":"قيرغيزستان","KH":"كمبوديا","KI":"كيريباتي","KN":"سانت كيتس ونيفيس","KR":"كوريا الجنوبية","KW":"الكويت","LA":"لاوس","LB":"لبنان","LR":"ليبيريا","LY":"ليبيا","LC":"سانت لوسيا","LI":"ليختنشتاين","LK":"سريلانكا","LS":"ليسوتو","LT":"ليتوانيا","LU":"لوكسمبورغ","LV":"لاتفيا","MO":"منطقة ماكاو الإدارية الخاصة","MF":"سان مارتن","MA":"المغرب","MC":"موناكو","MD":"مولدوفا","MG":"مدغشقر","MV":"جزر المالديف","MX":"المكسيك","MH":"جزر مارشال","MK":"مقدونيا الشمالية","ML":"مالي","MT":"مالطا","MM":"ميانمار (بورما)","ME":"الجبل الأسود","MN":"منغوليا","MP":"جزر ماريانا الشمالية","MZ":"موزمبيق","MR":"موريتانيا","MS":"مونتسرات","MQ":"جزر المارتينيك","MU":"موريشيوس","MW":"ملاوي","MY":"ماليزيا","YT":"مايوت","NA":"ناميبيا","NC":"كاليدونيا الجديدة","NE":"النيجر","NF":"جزيرة نورفولك","NG":"نيجيريا","NI":"نيكاراغوا","NU":"نيوي","NL":"هولندا","NO":"النرويج","NP":"نيبال","NR":"ناورو","NZ":"نيوزيلندا","OM":"عُمان","PK":"باكستان","PA":"بنما","PN":"جزر بيتكيرن","PE":"بيرو","PH":"الفلبين","PW":"بالاو","PG":"بابوا غينيا الجديدة","PL":"بولندا","PR":"بورتوريكو","KP":"كوريا الشمالية","PT":"البرتغال","PY":"باراغواي","PS":"الأراضي الفلسطينية","PF":"بولينيزيا الفرنسية","QA":"قطر","RE":"روينيون","RO":"رومانيا","RU":"روسيا","RW":"رواندا","SA":"المملكة العربية السعودية","SD":"السودان","SN":"السنغال","SG":"سنغافورة","GS":"جورجيا الجنوبية وجزر ساندويتش الجنوبية","SH":"سانت هيلينا","SJ":"سفالبارد وجان ماين","SB":"جزر سليمان","SL":"سيراليون","SV":"السلفادور","SM":"سان مارينو","SO":"الصومال","PM":"سان بيير ومكويلون","RS":"صربيا","SS":"جنوب السودان","ST":"ساو تومي وبرينسيبي","SR":"سورينام","SK":"سلوفاكيا","SI":"سلوفينيا","SE":"السويد","SZ":"إسواتيني","SX":"سانت مارتن","SC":"سيشل","SY":"سوريا","TC":"جزر توركس وكايكوس","TD":"تشاد","TG":"توغو","TH":"تايلاند","TJ":"طاجيكستان","TK":"توكيلاو","TM":"تركمانستان","TL":"تيمور - ليشتي","TO":"تونغا","TT":"ترينيداد وتوباغو","TN":"تونس","TR":"تركيا","TV":"توفالو","TW":"تايوان","TZ":"تنزانيا","UG":"أوغندا","UA":"أوكرانيا","UM":"جزر الولايات المتحدة النائية","UY":"أورغواي","US":"الولايات المتحدة","UZ":"أوزبكستان","VA":"الفاتيكان","VC":"سانت فنسنت وجزر غرينادين","VE":"فنزويلا","VG":"جزر فيرجن البريطانية","VI":"جزر فيرجن الأمريكية","VN":"فيتنام","VU":"فانواتو","WF":"جزر والس وفوتونا","WS":"ساموا","YE":"اليمن","ZA":"جنوب أفريقيا","ZM":"زامبيا","ZW":"زيمبابوي"}}

def localized(handler,s):
    url=urlsplit(handler.path)
    settings=SimpleCookie(handler.headers.get('Cookie',''))
    args=parse_qs(url.query)
    ar=args.get('lang',[''])[0]=='ar' if 'lang' in args else ('bv_lang' in settings and settings['bv_lang'].value=='ar')
    lang='ar' if ar else 'ur'
    alt='ur' if ar else 'ar'
    t=lambda a,b:b if ar else a
    def tr(x):
        return WORDS.get(x,(x,x))[int(ar)]
    if url.path=='/healthz':return lang,s
    target=url.path if url.path in ('/','/register','/founder','/payments','/login') else '/'
    params={k:v[0] for k,v in args.items() if k in ('role','market','service')}
    params['lang']=alt
    switch='<a class=lang lang='+alt+' href="'+esc(target+'?'+urlencode(params))+'">'+t('العربية','اردو')+'</a>'
    public=handler.command=='GET' and url.path in ('/payments','/register','/login','/founder','/') and not any(x in s for x in ('action="/logout"','action="/project"','action="/setup"'))
    logo='<a href="/" class=brand><svg viewBox="0 0 40 44" aria-hidden="true"><path fill="#164ed9" d="M1 11L20 1L39 11L29 16L20 11L11 16V26L20 31L29 26L20 21L30 16L39 21V32L20 43L1 32Z"/><path fill="#071f59" d="M1 11L11 16V26L20 31V43L1 32Z"/><path fill="#6ba8ff" d="M13 17L20 13L27 17L20 21Z"/></svg>'+tr('Buildverse')+'</a>'
    nav='<div class=top>'+logo+('<div class=menu><a href="/#services">Services</a><a href="/#guide">Guide</a><a href="/payments">Buildverse Payments</a></div>' if 'id=stage' in s else '')+'<div class=links>'+switch+('<a href="/login">Sign in</a><a class=btn href="/register">Register</a>' if public else '')+'</div></div>'
    def change(m):
        raw=m[1];x=raw.strip()
        if not x:return raw
        if x in WORDS:return raw.replace(x,tr(x))
        if re.fullmatch('Application #[0-9]+ received',x):return t('درخواست موصول ہوئی · ','تم استلام الطلب · ')+x.split()[1]
        if re.fullmatch('(Budget|Fee) in [A-Z]{3}',x):return (t('بجٹ','الميزانية') if x.startswith('Budget') else t('فیس','الأتعاب'))+' · '+x[-3:]
        if x.startswith('Client total ₹'):return raw.replace('Client total',t('کلائنٹ کی رقم','المبلغ على العميل')).replace('Buildverse commission for AASAA (1.5%)',t('آسا کا کمیشن (۱٫۵٪)','عمولة آسا (١٫٥٪)')).replace('Professional',t('ماہر کا حصہ','حصة المختص'))
        if x.startswith('Buildverse / '):return tr('Buildverse')+' / '+countries.get(x[13:],x[13:])
        if x.endswith(' days'):return raw[:-4]+t('دن','يوم')
        return raw
    countries={NAMES[k]:REGION_NAMES[lang][k] for k in NAMES}
    s=re.sub(r'<option value="([A-Z]{2})"([^>]*)>[^<]*</option>',lambda m:'<option value="'+m[1]+'"'+m[2]+'>'+REGION_NAMES[lang][m[1]]+' · '+CASH[m[1]]+'</option>',s)
    s=s.replace('Example: Studio 17',t('مثلاً اسٹوڈیو ۱۷','مثلًا استوديو ١٧'))
    if ar:s=s.replace('عمارت گھمانے کے لیے انگلی پھیریں یا تیر والے بٹن استعمال کریں','اسحب لتدوير المبنى أو استخدم مفاتيح الأسهم')
    return lang,re.sub(r'(?<=>)([^<>]+)(?=<)',change,nav+s)

class Handler(BaseHTTPRequestHandler):
    def connect(self):return psycopg.connect(os.environ["DATABASE_URL"].replace("-pooler.", "."),row_factory=dict_row,connect_timeout=12)
    def log_message(self,*args):pass
    def reply(self,s,status=200,cookie=None):
        notice='Global pilot · Singapore database · '+('Real checkout only for approved INR projects' if os.getenv('BV_ROUTE_MODE')=='live' else 'Test data only · No real payments')
        lang,body=localized(self,s+'<small>'+notice+'</small>')
        body=('<!doctype html><html dir="rtl" lang="'+lang+'"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+WORDS['Buildverse'][int(lang=='ar')]+'</title><style>'+STYLE+THEME+'</style><body>'+body+'</body></html>').encode()
        self.send_response(status)
        if 'lang' in parse_qs(urlsplit(self.path).query):self.send_header('Set-Cookie','bv_lang='+lang+'; Path=/; Max-Age=31536000; Secure; SameSite=Lax')
        self.send_header('Content-Type','text/html; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'sha256-xFBlp9f+3Y2+C0LLi7tMDd0TIdVWD2PeRLJhdv8jE6o='; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.send_header('Referrer-Policy','same-origin')
        self.send_header('X-Robots-Tag','noindex, nofollow')
        if cookie is not None:self.send_header('Set-Cookie','__Host-bv='+cookie+'; Secure; HttpOnly; SameSite=Strict; Path=/; Max-Age='+('28800' if cookie else '0'))
        if status==303:self.send_header('Location','/')
        self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
    def do_GET(self):
        post=self.command=='POST'
        try:
            if self.path=='/healthz' and not post:return self.reply('Buildverse 2.5 | Global pilot and founder checks passed')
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
            route=urlsplit(self.path).path
            if not post and route=='/payments':
                return self.reply(PUBLIC+'''<header><b>BUILDVERSE / INDIA</b><h1>Buildverse Payments</h1><p>Buildverse is operated by AASAA Private Limited.</p></header>
                <section><h2>How quotes work</h2>Clients post project briefs and professionals submit quotes. Selecting a quote closes bidding. It does not charge the client or create a contract.</section>
                <section><h2>Commission example</h2>The 1.5% commission comes out of the professional’s quote. The client pays no added commission.'''+breakdown(10000)+'''</section>'''+pp_info()+'''<section><h2>Testing and refunds</h2>PhonePe checkout is for testing only. No funds are collected, so no refunds or payouts arise from these tests. Do not send money to a personal UPI ID or scan a QR code to activate a pilot account.</section>''')
            if not post and route=='/phonepe-return':
                return self.reply('<section><h2>Buildverse Payments · PhonePe sandbox</h2>Return to your project and select Check PhonePe test status. This page does not confirm payment.<p><a href="/">Open Buildverse</a></p></section>')
            if not post and route=='/register':return self.reply(register_page(self.path))
            if not post and not key and route=='/':return self.reply(home())
            if not post and not google and route not in ('/','/login','/founder'):return self.reply('Not found',404)
            if not post and not key and not google:
                link='<a href="/google">Continue with Google</a>' if google_ready() else ''
                owner=urlsplit(self.path).path=='/founder'
                title='Founder dashboard' if owner else 'Member sign-in'
                hint='Use your separate founder code. Leave OTP blank until setup.' if owner else 'Use your private code to check approval or open your workspace.'
                swap='<a href="/login">Member sign-in</a>' if owner else '<a href="/register">Register</a> · <a href="/founder">Founder sign-in</a>'
                return self.reply('<header><b>Buildverse / Global pilot 2.5</b><h1>'+title+'</h1>'+hint+'</header><section>'+form('login',field('key','Private access code','password',32)+OTP,'Open workspace')+('' if owner else link)+swap+'</section>')
            with self.connect() as db:
                if post and self.path=='/register':
                    body,status=apply_public(db,d);db.commit()
                    return self.reply(body,status)
                if (post and self.path=='/login') or google:
                    u=google_user(db,jar,self.path) if google else member(db,d.get('key','').strip())
                    if not google and not u:
                        req=db.execute("SELECT state FROM bv_requests WHERE digest=%s AND state IN ('pending','declined')",(digest(d.get('key','').strip()),)).fetchone()
                        if req:
                            message='Awaiting founder approval' if req['state']=='pending' else 'Application declined'
                            return self.reply(PUBLIC+'<section><h2>'+message+'</h2><a href="/login">Return to sign in</a></section>')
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
                    elif self.path=='/review':
                        review(db,u,d);db.commit()
                        return self.reply('',303)
                    elif self.path=='/admin':
                        token=admin_change(db,u,d)
                        db.commit()
                        if token:
                            return self.reply('<section><h2>Private member code</h2>Copy now. This code is displayed once. No invitation was sent.<p>'+token+'</p><a href="/">Return to dashboard</a></section>')
                        return self.reply('',303)
                    elif u['kind']=='founder':raise ValueError()
                    elif self.path in ('/phonepe','/phonepecheck'):
                        message=pp_checkout(db,u,d,self.path)
                        db.commit()
                        if message:return self.reply('<section>'+esc(message)+' <a href="/">Back to projects</a></section>')
                    elif self.path in ('/route','/routecheck'):route_checkout(db,u,d,self.path)
                    elif self.path in ('/checkout','/check'):checkout(db,u,d,self.path)
                    else:update(db,u,self.path,d)
                    db.commit()
                    return self.reply('',303)
                if u['kind']=='founder':
                    market=parse_qs(urlsplit(self.path).query).get('market',[''])[0]
                    return self.reply(founder(db,u,market))
                extra='<section>Authenticator OTP enabled</section>' if u['secured'] else form('setup','','Set up authenticator OTP')
                return self.reply(board(db,u)+extra)
        except (KeyError,ValueError,psycopg.IntegrityError):return self.reply('Check the details and project status. <a href="/">Return</a>',400)
        except Exception as ex:
            logging.error('Request failed %s',type(ex).__name__)
            return self.reply('Service unavailable. <a href="/">Retry</a>',503)
    do_POST=do_GET
def verify_release():
    import http.client,threading,contextlib
    with psycopg.connect(os.environ['DATABASE_URL'].replace('-pooler.', '.'),row_factory=dict_row,connect_timeout=15) as conn:
        conn.execute('SET LOCAL search_path TO pg_temp, public')
        for name in ('members','projects','bids','bv_sessions','bv_auth','bv_checkout','bv_audit','bv_requests'):
            conn.execute('CREATE TEMP TABLE '+name+' (LIKE public.'+name+' INCLUDING ALL) ON COMMIT DROP')
        class TestTransaction:
            execute=conn.execute
            def commit(self):pass
        class Probe(Handler):
            def connect(self):return contextlib.nullcontext(TestTransaction())
        srv=ThreadingHTTPServer(('127.0.0.1',0),Probe)
        threading.Thread(target=srv.serve_forever,daemon=True).start()
        def request(path='/',fields=None,cookie='',expected=200):
            h=http.client.HTTPConnection('127.0.0.1',srv.server_port,timeout=10)
            h.request('GET' if fields is None else 'POST',path,None if fields is None else urlencode(fields),{'Origin':ORIGIN,'Host':urlsplit(ORIGIN).hostname,'Content-Type':'application/x-www-form-urlencoded','Cookie':cookie})
            r=h.getresponse();body=r.read().decode();h.close()
            if r.status!=expected:raise RuntimeError('Probe '+path+' returned '+str(r.status))
            return (r.getheader('Set-Cookie') or '').split(';')[0],body
        try:
            for m in ('IN','SA','BR'):
                users=[]
                for role in ('client','professional'):
                    pin=secrets.token_hex(16)
                    conn.execute('INSERT INTO members(label,market,kind,digest) VALUES(%s,%s,%s,%s)',(m+role,m,role,digest(pin)))

                    cookie=request('/login',dict(key=pin),expected=303)[0]
                    users.append(cookie)
                a,b=users
                request('/project',dict(title='Probe '+m,city=CITIES.get(m,['São Paulo'])[0],scope='Sample',budget='100'),a,303)
                pid=conn.execute('SELECT max(id) AS n FROM projects').fetchone()['n']
                body=request(cookie=b)[1]
                if 'Probe '+m not in body or (m=='SA' and 'Probe IN' in body):raise RuntimeError('market')
                request('/quote',dict(project=pid,fee=70,days=3,note='Draft'),b,303)
                bid=conn.execute('SELECT max(id) AS n FROM bids').fetchone()['n']
                request('/prefer',dict(bid=bid,approve='yes'),b,400)
                request('/prefer',dict(bid=bid,approve='yes'),a,303)
                if 'منتخب پیشکش' not in request(cookie=a)[1]:raise RuntimeError('preference')
                request('/logout',{},a,303);request(cookie=a,expected=401)
                request('/setup',{},b)
                secret=conn.execute('SELECT setup FROM bv_sessions WHERE setup IS NOT NULL').fetchone()['setup']
                n=int(time.time())//30
                request('/enable',dict(otp=totp(secret,n)),b)
                request('/login',dict(key=pin,otp=totp(secret,n)),expected=401)
                request('/login',dict(key=pin,otp=totp(secret,n+1)),expected=303)
            if len(REGIONS)!=249 or provider('BR'):raise RuntimeError('market coverage')
            pin=secrets.token_hex(16)
            conn.execute("INSERT INTO members(label,market,kind,digest) VALUES('Pilot owner','GLOBAL','founder',%s)",(digest(pin),))

            owner=request('/login',dict(key=pin),expected=303)[0]
            admin=request(cookie=owner)[1]
            if 'بانی کا انتظامی صفحہ' not in admin or 'São Paulo' not in admin or 'INR 100' not in admin or 'SAR 100' not in admin:raise RuntimeError('dashboard')
            invite=dict(op='invite',reason='Pilot check',approve='yes',market='JP',label='New tester',role='client')
            request('/admin',invite,owner,400)
            request('/setup',{},owner)
            secret=conn.execute('SELECT setup FROM bv_sessions WHERE setup IS NOT NULL').fetchone()['setup']
            n=int(time.time())//30
            request('/enable',dict(otp=totp(secret,n)),owner)
            owner=request('/login',dict(key=pin,otp=totp(secret,n+1)),expected=303)[0]
            request('/admin',dict(invite,role='founder'),owner,400)
            reply=request('/admin',invite,owner)[1]
            invite_key=re.search('<p>([0-9a-f]{32})</p>',reply).group(1)
            member_cookie=request('/login',dict(key=invite_key),expected=303)[0]
            request('/admin',invite,member_cookie,400)
            if 'بانی کا انتظامی صفحہ' in request('/founder',cookie=member_cookie)[1]:raise RuntimeError('isolation')
            target=conn.execute("select id from members where label='New tester'").fetchone()['id']
            action=dict(member=target,reason='Review test',op='pause',approve='yes')
            request('/admin',dict(action,approve='no'),owner,400)
            request('/admin',action,owner,303)
            request(cookie=member_cookie,expected=401)
            request('/login',dict(key=invite_key),expected=401)
            request('/admin',dict(action,op='resume'),owner,303)
            request('/login',dict(key=invite_key),expected=303)
            panel=request('/?market=JP',cookie=owner)[1]
            if 'New tester' not in panel or 'Probe BR' in panel or 'Review test' not in panel:raise RuntimeError('filter')
            if 'اپنی ٹیم چنیں۔' not in request()[1] or 'ظاہری نام' not in request('/register')[1]:raise RuntimeError('public home')
            if 'اختر فريقك.' not in request('/?lang=ar')[1]:raise RuntimeError('Arabic home')
            formdata=dict(label='Sample',city='Paris',market='FR',role='professional',service='Architecture',consent='yes')
            request('/register',dict(formdata,role='founder'),expected=400)
            request('/register',dict(formdata,consent='no'),expected=400)
            for decision in ('approved','declined'):
                response=request('/register',formdata,expected=201)[1]
                code=re.search('class=code>([a-f0-9]{32})<',response).group(1)
                rid=conn.execute('SELECT max(id) AS n FROM bv_requests').fetchone()['n']
                if 'بانی کی منظوری باقی ہے' not in request('/login',dict(key=code))[1]:raise RuntimeError('pending')
                reviewer=dict(request=rid,decision=decision,reason='Test only',confirm='yes')
                request('/review',reviewer,owner,303)
                request('/review',reviewer,owner,400)
                if decision=='approved':
                    session=request('/login',dict(key=code),expected=303)[0]
                    if 'فرانس' not in request(cookie=session)[1]:raise RuntimeError('wrong market')
                    request('/review',reviewer,session,400)
                elif 'درخواست مسترد ہوئی' not in request('/login',dict(key=code))[1]:raise RuntimeError('decline')
        finally:srv.shutdown();srv.server_close()
    print('PASS public registration, approval, decline, member login, founder controls, access history, 249 markets and HTTP probe: IN SA BR, login, role isolation, preference, logout, OTP replay rejection',flush=True)
if __name__=='__main__':
    verify_release()
    ThreadingHTTPServer(('0.0.0.0',int(os.getenv('PORT','10000'))),Handler).serve_forever()
