"""Buildverse invitation-only pilot. No contracts or payments."""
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
PUBLIC="""<style>
body{max-width:1180px;padding:18px 4%;background:#f6f4ec}nav,.row{display:flex;gap:16px;align-items:center;justify-content:space-between;flex-wrap:wrap}nav{padding:5px 0 20px}nav strong{font-size:24px;letter-spacing:-1px}nav i{color:#cb5a2d}a{text-decoration:none}nav a{font-weight:600;font-size:14px}.btn{display:inline-block;background:#ffba82;color:#123a38;padding:12px 19px;border-radius:9px;font-weight:650}.alt{color:white;background:transparent;border:1px solid #9ac5b7}header{display:grid;grid-template-columns:1.2fr 1fr;align-items:center;margin:0 0 28px;padding:5%;overflow:hidden;background:#103d3c}header h1{font:normal clamp(38px,5vw,67px)/1.04 Georgia;letter-spacing:-1.5px;margin:19px 0}header p{color:#d0e3da;font-size:17px;max-width:440px;margin-bottom:24px}header b{font-size:11px;letter-spacing:2px}.actions{display:flex;gap:10px;flex-wrap:wrap}svg{width:100%;height:auto}.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:18px 0 26px}.grid a{padding:21px;background:white;border:1px solid #d6ded7;border-radius:13px}.grid a:hover{border-color:#b55a26}.grid strong{font-size:18px}.grid span{color:#a2461f;float:right}.grid small{display:block;margin-top:8px}footer{padding:14px 0;border-top:1px solid #c6d4cb;margin:20px 0}.formbox{max-width:580px;margin:auto}input[type=checkbox]{width:auto;display:inline}.code{padding:15px;background:#e5efe9;user-select:all;font:16px monospace;overflow-wrap:anywhere}section a,footer a{text-decoration:underline}
@media(max-width:730px){header{grid-template-columns:1fr;padding:24px 20px 0}header p{font-size:15px;margin:14px 0}svg{max-height:193px;margin:4px auto 0}.grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}.grid a{padding:13px}.grid strong{font-size:15px}.btn{padding:11px 12px;font-size:14px}nav{gap:8px}nav strong{font-size:21px}.row{gap:8px}nav a{font-size:13px}}
</style><nav><a href="/"><strong><i>◢</i> Buildverse</strong></a><div class=row><a href="/login">Sign in</a><a class=btn href="/register">Register</a></div></nav>"""
def home():
    cards=''.join(f'<a href="/register?service={i}"><span>↗</span><strong>{service}</strong><small>{desc}</small></a>' for i,(service,desc) in enumerate(SERVICES.items()))
    return PUBLIC+"""<header><div><b>GLOBAL PILOT &nbsp; / &nbsp; AASAA</b><h1>Find your team.<br>Build your project.</h1><p>Post a brief, compare fees and timelines, or offer your services on projects in your market.</p><div class=actions><a class=btn href="/register?role=client">I have a project</a><a class="btn alt" href="/register?role=professional">I offer services</a></div></div>
<svg viewBox="0 0 420 340" aria-label="Architectural line drawing of a courtyard building" role="img">
<defs><pattern id="grid" width="26" height="15" patternUnits="userSpaceOnUse"><path d="M0 0L26 15M0 15L26 0" stroke="#a0d5c3" opacity=".16" stroke-width=".7"/></pattern><pattern id="fins" width="9" height="10" patternUnits="userSpaceOnUse"><path d="M0 0V10" stroke="#c4ded0" stroke-width="3"/></pattern></defs>
<circle cx="286" cy="103" r="81" fill="#ffba82"/><path fill="url(#grid)" d="M0 0H420V340H0Z"/>
<g stroke="#deecdf" stroke-width="1.4" stroke-linejoin="round" fill="#103d3c"><path d="M9 214L194 112L411 222L223 332Z"/>
<path d="M44 135L181 62L280 113V222L144 297L44 244Z" fill="#255956"/><path d="M44 135L181 62L280 113L144 187Z" fill="#b9d6c8"/><path d="M144 187L280 113V222L144 297Z" fill="#143f3f"/><path fill="url(#fins)" d="M51 151L137 196V279L51 235Z"/><path d="M44 189L144 242L280 168" fill="none"/>
<path d="M177 184L301 117L379 157V237L254 304L177 264Z" fill="#2d6660"/><path d="M177 184L301 117L379 157L254 225Z" fill="#f5e6cd"/><path d="M254 225L379 157V237L254 304Z"/><path d="M267 231L366 177V231L267 285Z" fill="url(#fins)"/><path d="M198 275V231Q198 208 214 218Q232 225 232 247V293Z" fill="#ffba82"/>
<path d="M44 112V265M144 170V319M379 132V264M23 124L158 195M239 233L401 145" stroke-dasharray="3 5" fill="none" opacity=".55"/></g></svg></header>
<div class=row><h2>Explore services</h2><small>249 countries and territories</small></div><div class=grid>"""+cards+"""</div><section><h2>How to join</h2>Choose your role and market, then save your private code. The founder reviews each application. Sign in with your code to check your status. Approved members can post briefs or quote on projects in their own market.</section><footer class=row><small>Buildverse · AASAA Private Limited</small><a href="/founder">Founder sign-in</a></footer>"""
def register_page(path):
    q=parse_qs(urlsplit(path).query)
    service=''.join(f'<option {"selected" if str(i)==q.get("service",[""])[0] else ""}>{k}</option>' for i,k in enumerate(SERVICES))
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
    return db.execute('SELECT id,label,kind,market FROM members WHERE enabled AND kind<>\'founder\' AND id=%s AND NOT EXISTS(SELECT 1 FROM bv_auth WHERE uid=members.id)',(int(uid),)).fetchone()
def provider(m):
    if m=='IN':
        k=os.getenv('RAZORPAY_KEY_ID','');s=os.getenv('RAZORPAY_KEY_SECRET','')
        if k.startswith('rzp_test_') and s:return ('https://api.razorpay.com/v1/payment_links',k+':'+s)
    elif m=='SA':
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
    def connect(self):return psycopg.connect(os.environ["DATABASE_URL"].replace("-pooler.", "."),row_factory=dict_row,connect_timeout=12)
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
            if self.path=='/healthz' and not post:return self.reply('Buildverse 2.4 | Global pilot and founder checks passed')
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
            if not post and route=='/register':return self.reply(register_page(self.path))
            if not post and not key and route=='/':return self.reply(home())
            if not post and not google and route not in ('/','/login','/founder'):return self.reply('Not found',404)
            if not post and not key and not google:
                link='<a href="/google">Continue with Google</a>' if google_ready() else ''
                owner=urlsplit(self.path).path=='/founder'
                title='Founder dashboard' if owner else 'Member sign-in'
                hint='Use your separate founder code. Leave OTP blank until setup.' if owner else 'Use your private code to check approval or open your workspace.'
                swap='<a href="/login">Member sign-in</a>' if owner else '<a href="/register">Register</a> · <a href="/founder">Founder sign-in</a>'
                return self.reply('<header><b>Buildverse / Global pilot 2.4</b><h1>'+title+'</h1>'+hint+'</header><section>'+form('login',field('key','Private access code','password',32)+OTP,'Open workspace')+('' if owner else link)+swap+'</section>')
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
                if 'Preferred quote' not in request(cookie=a)[1]:raise RuntimeError('preference')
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
            if 'Founder dashboard' not in admin or 'São Paulo' not in admin or 'INR 100' not in admin or 'SAR 100' not in admin:raise RuntimeError('dashboard')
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
            if 'Founder dashboard' in request('/founder',cookie=member_cookie)[1]:raise RuntimeError('isolation')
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
            if 'Find your team' not in request()[1] or 'Public alias' not in request('/register')[1]:raise RuntimeError('public home')
            formdata=dict(label='Sample',city='Paris',market='FR',role='professional',service='Architecture',consent='yes')
            request('/register',dict(formdata,role='founder'),expected=400)
            request('/register',dict(formdata,consent='no'),expected=400)
            for decision in ('approved','declined'):
                response=request('/register',formdata,expected=201)[1]
                code=re.search('class=code>([a-f0-9]{32})<',response).group(1)
                rid=conn.execute('SELECT max(id) AS n FROM bv_requests').fetchone()['n']
                if 'Awaiting founder approval' not in request('/login',dict(key=code))[1]:raise RuntimeError('pending')
                reviewer=dict(request=rid,decision=decision,reason='Test only',confirm='yes')
                request('/review',reviewer,owner,303)
                request('/review',reviewer,owner,400)
                if decision=='approved':
                    session=request('/login',dict(key=code),expected=303)[0]
                    if 'France' not in request(cookie=session)[1]:raise RuntimeError('wrong market')
                    request('/review',reviewer,session,400)
                elif 'Application declined' not in request('/login',dict(key=code))[1]:raise RuntimeError('decline')
        finally:srv.shutdown();srv.server_close()
    print('PASS public registration, approval, decline, member login, founder controls, access history, 249 markets and HTTP probe: IN SA BR, login, role isolation, preference, logout, OTP replay rejection',flush=True)
if __name__=='__main__':
    verify_release()
    ThreadingHTTPServer(('0.0.0.0',int(os.getenv('PORT','10000'))),Handler).serve_forever()
