"""First-party, non-tracking SEO for the public FastAPI clinic website."""
from __future__ import annotations
from functools import lru_cache
from html import escape
import json
import hashlib,base64
import os
from pathlib import Path
import re
from urllib.parse import urlsplit
from xml.etree.ElementTree import Element, SubElement, tostring

from fastapi import HTTPException, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, Response, FileResponse
from seo_pages import SERVICES, BOOKS

ROOT=Path(__file__).resolve().parent
HOME_TITLE='Dentist in Hyderabad, Pakistan | Dr. Warda Shaikh, BDS'
HOME_DESC='Dr. Warda Shaikh, registered dental surgeon in Sadar, Hyderabad, Sindh, Pakistan. Book dental consultations, explore teeth treatments and BDS dental eBooks.'
PAGE_CONFIG={
    '/dental-services': (SERVICES, 'en', '/ur/dental-services', '/dental-books'),
    '/dental-books': (BOOKS, 'en', '/ur/dental-books', '/dental-services'),
    '/ur/dental-services': (SERVICES, 'ur', '/dental-services', '/ur/dental-books'),
    '/ur/dental-books': (BOOKS, 'ur', '/dental-books', '/ur/dental-services'),
}
PUBLIC_PATHS=('/', *PAGE_CONFIG)
PUBLIC_ASSETS=('/favicon.ico','/favicon.png')
NOINDEX='noindex, nofollow'
SECURE={'X-Frame-Options':'DENY','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer'}
SAFE_ORIGIN=re.compile(r'https://[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?')
ADDR='Quaid-e-Azam Center, Sadar, Hyderabad, Sindh, Pakistan'
PHONE='+923163999649'

def public_origin():
    # Inherit the hosting launcher's canonical HTTPS origin; never trust Host headers.
    # Keep every preview and local server out of search until explicitly enabled.
    origin=os.environ.get('ADMIN_ORIGIN','').rstrip('/')
    if os.environ.get('APP_ENV')!='production' or os.environ.get('SEO_INDEXING')!='1':
        return ''
    if not SAFE_ORIGIN.fullmatch(origin):
        return ''
    host=urlsplit(origin).hostname
    if not host or '.' not in host or any(not p or len(p)>63 or p.startswith('-') or p.endswith('-') for p in host.split('.')):
        return ''
    if host.endswith(('.local','.localhost','.test','.invalid')) or host.replace('.','').isdigit():
        return ''
    return origin

def metadata(title,description,path,origin,lang='en',alternates=None):
    esc=lambda x: escape(x,quote=True)
    tags=[f'<meta name="description" content="{esc(description)}">',
          '<meta name="robots" content="'+('index, follow' if origin else NOINDEX)+'">',
          '<meta property="og:type" content="website">',
          f'<meta property="og:title" content="{esc(title)}">',
          f'<meta property="og:description" content="{esc(description)}">',
          '<meta property="og:site_name" content="Dr. Warda Shaikh Personal Dental Care">',
          f'<meta property="og:locale" content="{"ur_PK" if lang=="ur" else "en_PK"}">',
          '<meta name="twitter:card" content="summary">',
          f'<meta name="twitter:title" content="{esc(title)}">',
          f'<meta name="twitter:description" content="{esc(description)}">']
    if origin:
        tags.extend([f'<link rel="canonical" href="{esc(origin+path)}">',
                     f'<meta property="og:url" content="{esc(origin+path)}">'])
        if alternates:
            for code,route in alternates.items():
                tags.append(f'<link rel="alternate" hreflang="{code}" href="{esc(origin+route)}">')
    return '\n'.join(tags)

def business_json(origin):
    # Facts copied from the existing clinic's public site. No rating or fabricated coordinates.
    data={'@context':'https://schema.org','@type':'Dentist',
          '@id':origin+'/#clinic' if origin else None,
          'name':'Dr. Warda Shaikh','description':HOME_DESC,
          'telephone':PHONE,'email':'drwardashaikh4@gmail.com',
          'address':{'@type':'PostalAddress','streetAddress':'Quaid-e-Azam Center, Sadar','addressLocality':'Hyderabad','addressRegion':'Sindh','addressCountry':'PK'},
          'openingHoursSpecification':[{'@type':'OpeningHoursSpecification',
            'dayOfWeek':['Monday','Tuesday','Wednesday','Thursday','Saturday'],
            'opens':'16:00','closes':'21:00'}],
          'sameAs':['https://www.instagram.com/drwardashaikh','https://www.linkedin.com/in/wardashaikh','https://youtube.com/@drwardashaik']}
    if origin:data['url']=origin+'/'
    else:data.pop('@id')
    return '<script type="application/ld+json">'+json.dumps(data,ensure_ascii=False).replace('<','\\u003c')+'</script>'

def homepage_markup(original,origin):
    # Preserve the layout, and re-sign only the existing translation script after extending its dictionary.
    html=re.sub(r'<title>[^<]*</title>',f'<title>{HOME_TITLE}</title>',original,count=1,flags=re.I)
    html=re.sub(r'<meta\s+name="claude:search"[^>]*>','',html,count=1,flags=re.I)
    additions=metadata(HOME_TITLE,HOME_DESC,'/',origin)+'\n'+business_json(origin)
    html=html.replace('</head>',additions+'\n</head>',1)
    footer=html.rfind('</footer>')
    if footer<0:raise RuntimeError('Homepage footer missing')
    old='<li><a href="#learn">Learn</a></li>'
    links=old+'<li><a data-seo-page="/dental-services" href="/dental-services">Dental treatments</a></li><li><a data-seo-page="/dental-books" href="/dental-books">BDS study resources</a></li>'
    before=html[:footer]
    if old not in before:raise RuntimeError('Homepage footer navigation missing')
    start=before.rfind(old)
    html=before[:start]+links+before[start+len(old):]+html[footer:]
    # The original Urdu switch translates document.title using an exact dictionary key.
    # Extend that dictionary and point the new links at the corresponding Urdu URLs.
    scripts=list(re.finditer(r'<script(?:\s[^>]*)?>(.*?)</script>',html,re.S))
    candidates=[m for m in scripts if 'const originalTitle=document.title' in m.group(1)]
    if len(candidates)!=1:raise RuntimeError('Homepage translation script missing')
    match=candidates[0]
    old_js=match.group(1)
    needle='const originalTitle=document.title,obs=new MutationObserver(render);'
    translations={
        HOME_TITLE:'حیدرآباد، پاکستان میں ڈینٹسٹ | ڈاکٹر وردہ شیخ، بی ڈی ایس',
        'Dental treatments':'دانتوں کے علاج',
        'BDS study resources':'بی ڈی ایس کے تعلیمی وسائل',
    }
    if old_js.count(needle)!=1:raise RuntimeError('Unexpected translation script')
    new_js=old_js.replace(needle,'Object.assign(dict,'+json.dumps(translations,ensure_ascii=False)+');\n'+needle)
    title_line='if(full)document.title=ur?dict[originalTitle]:originalTitle;'
    replacement="if(full){document.title=ur?(dict[originalTitle]||originalTitle):originalTitle;document.querySelectorAll('[data-seo-page]').forEach(a=>a.setAttribute('href',(ur?'/ur':'')+a.dataset.seoPage));}"
    if new_js.count(title_line)!=1:raise RuntimeError('Unexpected translation title handler')
    new_js=new_js.replace(title_line,replacement)
    js_hash=lambda js: base64.b64encode(hashlib.sha256(js.encode('utf-8')).digest()).decode('ascii')
    old_hash,new_hash=js_hash(old_js),js_hash(new_js)
    if html.count('sha256-'+old_hash)!=1:raise RuntimeError('Original translation CSP hash missing')
    html=html[:match.start(1)]+new_js+html[match.end(1):]
    return html.replace('sha256-'+old_hash,'sha256-'+new_hash,1)

@lru_cache(maxsize=4)
def homepage(origin):
    return homepage_markup((ROOT/'index.html').read_text(encoding='utf8'),origin)

CSS="""*{box-sizing:border-box}html{color-scheme:light;scroll-behavior:smooth}body{margin:0;background:#fff;color:#172e3e;font:16px/1.7 system-ui,-apple-system,Segoe UI,sans-serif}a{color:#275f70;text-underline-offset:3px}a:focus-visible{outline:3px solid #39a0b2;outline-offset:4px}header,footer{border-bottom:1px solid #d5e6ec}header .bar,footer .bar{max-width:1056px;margin:auto;padding:18px 24px;display:flex;gap:16px;align-items:center;justify-content:space-between;flex-wrap:wrap}.brand{font-family:Georgia,serif;font-weight:700;font-size:22px;color:inherit;text-decoration:none}nav{display:flex;gap:16px;flex-wrap:wrap;align-items:center}nav a{font-size:14px;font-weight:600;text-decoration:none}.hero{background:#eef7fa;border-bottom:1px solid #d5e6ec}.wrap{max-width:1056px;margin:auto;padding:44px 24px}.hero .wrap{padding:60px 24px}h1,h2,h3{font-family:Georgia,serif;line-height:1.18;margin:0 0 16px}h1{font-size:clamp(32px,5vw,50px);max-width:780px}h2{font-size:29px}h3{font-size:23px}p{margin:0 0 13px;max-width:74ch}.intro{font-size:18px;color:#48616f}.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px}.card{padding:24px;border:1px solid #d5e6ec;border-radius:16px;background:#fff}.summary{color:#275f70;font-weight:600}.panel{margin-top:28px;background:#eef7fa;padding:26px;border-radius:16px}.btn{display:inline-block;margin:10px 0;padding:12px 19px;background:#2b6a7a;color:white;border-radius:8px;font-weight:650;text-decoration:none}.links{display:flex;gap:20px;flex-wrap:wrap;margin-top:18px}.address{margin:20px 0;color:#48616f}.quiet{font-size:14px;color:#48616f}footer{border-top:1px solid #d5e6ec;border-bottom:0}footer .bar{font-size:14px}html[dir=rtl] h1,html[dir=rtl] h2,html[dir=rtl] h3,html[dir=rtl] .brand{font-family:system-ui,sans-serif;line-height:1.5}@media(max-width:650px){.grid{grid-template-columns:1fr}.hero .wrap{padding:36px 20px}.wrap{padding:30px 20px}.card{padding:20px}.brand{font-size:20px}header .bar,footer .bar{padding:16px 20px}}@media(prefers-color-scheme:dark){html:not([data-theme=light]){color-scheme:dark}html:not([data-theme=light]) body{background:#0d1b24;color:#e8f1f5}html:not([data-theme=light]) :is(.hero,.panel){background:#12262f}html:not([data-theme=light]) .card{background:#15303b}html:not([data-theme=light]) :is(header,footer,.hero,.card){border-color:#2a4653}html:not([data-theme=light]) :is(a,.summary){color:#7bd2e4}html:not([data-theme=light]) :is(.intro,.quiet,.address){color:#a7bbc6}html:not([data-theme=light]) .btn{color:white}}html[data-theme=dark]{color-scheme:dark}html[data-theme=dark] body{background:#0d1b24;color:#e8f1f5}html[data-theme=dark] :is(.hero,.panel){background:#12262f}html[data-theme=dark] .card{background:#15303b}html[data-theme=dark] :is(header,footer,.hero,.card){border-color:#2a4653}html[data-theme=dark] :is(a,.summary){color:#7bd2e4}html[data-theme=dark] :is(.intro,.quiet,.address){color:#a7bbc6}html[data-theme=dark] .btn{color:white}"""
THEME_SCRIPT="""try{var t=localStorage.getItem('dws-theme');if(t==='dark'||t==='light')document.documentElement.dataset.theme=t}catch(e){}"""
THEME_HASH=base64.b64encode(hashlib.sha256(THEME_SCRIPT.encode()).digest()).decode()
LANDING_HEADERS={**SECURE,'Content-Security-Policy':f"default-src 'none'; script-src 'sha256-{THEME_HASH}'; style-src 'unsafe-inline'; img-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"}

def landing(path,origin):
    collection,lang,other_lang,related=PAGE_CONFIG[path]
    d=collection[lang]
    ur=lang=='ur'
    labels={'brand':'ڈاکٹر وردہ شیخ' if ur else 'Dr. Warda Shaikh',
            'home':'مرکزی صفحہ' if ur else 'Home',
            'contact':'رابطہ' if ur else 'Contact',
            'phone':'کلینک سے رابطہ' if ur else 'Contact the clinic',
            'language':'English' if ur else 'اردو',
            'hours':'پیر، منگل، بدھ، جمعرات، ہفتہ: شام ۴ سے رات ۹ بجے' if ur else 'Mon, Tue, Wed, Thu, Sat: 4–9 PM (Pakistan time)',
            'disclaimer':'تعلیمی معلومات انفرادی معائنے یا علاج کا متبادل نہیں ہیں۔' if ur else 'Educational information does not replace individual dental assessment or treatment.'}
    e=escape
    langs={'en':other_lang if ur else path,'ur':path if ur else other_lang,'x-default':other_lang if ur else path}
    cards=''.join(f'<article class="card"><h2>{e(h)}</h2><p class="summary">{e(s)}</p><p>{e(t)}</p></article>' for h,s,t in d['sections'])
    cta='/#book' if collection is SERVICES else '/#books'
    gallery=f'<a href="/#treatments">{e(d["gallery"])}</a>' if collection is SERVICES else ''
    return f"""<!doctype html><html lang="{lang}" dir="{'rtl' if ur else 'ltr'}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(d['title'])}</title><link rel="icon" type="image/png" sizes="96x96" href="/favicon.png">{metadata(d['title'],d['description'],path,origin,lang,langs)}<script>{THEME_SCRIPT}</script><style>{CSS}</style></head><body><header><div class="bar"><a class="brand" href="/">{e(labels['brand'])}</a><nav aria-label="{'مرکزی نیویگیشن' if ur else 'Main navigation'}"><a href="/">{e(labels['home'])}</a><a href="/#contact">{e(labels['contact'])}</a><a href="{other_lang}" hreflang="{'en' if ur else 'ur'}" lang="{'en' if ur else 'ur'}">{e(labels['language'])}</a></nav></div></header><main><div class="hero"><div class="wrap"><h1>{e(d['h1'])}</h1><p class="intro">{e(d['intro'])}</p><a class="btn" href="{cta}">{e(d['cta'])}</a></div></div><div class="wrap"><div class="grid">{cards}</div><section class="panel"><h2>{e(d['visit_title'])}</h2><p>{e(d['visit_text'])}</p><a class="btn" href="{cta}">{e(d['cta'])}</a></section><div class="links">{gallery}<a href="/#learn">{e(d['learn'])}</a><a href="{related}">{e(d['other'])}</a></div><div class="address"><h2>{e(labels['phone'])}</h2><p>{e(ADDR)}<br>{e(labels['hours'])}<br><a href="tel:{PHONE}" dir="ltr">{PHONE}</a> · <a href="https://wa.me/923163999649" rel="noreferrer">WhatsApp</a></p></div><p class="quiet">{e(labels['disclaimer'])}</p></div></main><footer><div class="bar"><a class="brand" href="/">{e(labels['brand'])}</a><span>{e(ADDR)}</span></div></footer></body></html>"""

def install(app):
    @app.middleware('http')
    async def indexing_policy(request:Request,call_next):
        response=await call_next(request)
        # All current and future non-public routes remain marked noindex, including admin, API,
        # raw-file 404s and private book page images. This is not an access-control mechanism.
        if not public_origin() or request.url.path not in (*PUBLIC_PATHS,*PUBLIC_ASSETS) or response.status_code!=200:
            response.headers['X-Robots-Tag']=NOINDEX
        return response

    @app.api_route('/',methods=['GET','HEAD'],include_in_schema=False)
    def home():
        return HTMLResponse(homepage(public_origin()),headers=SECURE)

    def page_handler(path):
        def handle():
            return HTMLResponse(landing(path,public_origin()),headers=LANDING_HEADERS)
        return handle
    for path in PAGE_CONFIG:
        app.add_api_route(path,page_handler(path),methods=['GET','HEAD'],include_in_schema=False)

    @app.api_route('/favicon.png',methods=['GET','HEAD'],include_in_schema=False)
    def favicon_png():
        return FileResponse(ROOT/'favicon.png',media_type='image/png',headers={'Cache-Control':'public, max-age=86400','X-Content-Type-Options':'nosniff'})

    @app.api_route('/favicon.ico',methods=['GET','HEAD'],include_in_schema=False)
    def favicon_ico():
        return FileResponse(ROOT/'favicon.ico',media_type='image/x-icon',headers={'Cache-Control':'public, max-age=86400','X-Content-Type-Options':'nosniff'})

    @app.api_route('/robots.txt',methods=['GET','HEAD'],include_in_schema=False)
    def robots():
        origin=public_origin()
        # A crawler needs to read noindex headers, so do not disallow these URLs.
        # Authorization, not robots.txt, protects restricted content.
        lines=['User-agent: *','Allow: /']
        if origin:
            lines.append('Sitemap: '+origin+'/sitemap.xml')
        return PlainTextResponse('\n'.join(lines)+'\n')

    @app.api_route('/sitemap.xml',methods=['GET','HEAD'],include_in_schema=False)
    def sitemap():
        origin=public_origin()
        if not origin:raise HTTPException(404)
        ns='http://www.sitemaps.org/schemas/sitemap/0.9'
        root=Element('urlset',xmlns=ns)
        for path in PUBLIC_PATHS:
            SubElement(SubElement(root,'url'),'loc').text=origin+path
        return Response(tostring(root,encoding='utf-8',xml_declaration=True),media_type='application/xml')
