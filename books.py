"""Private PDF sales. No public storage mount. Payment state is server-only."""
import hashlib,json,os,re,secrets,time,threading,unicodedata
from collections import deque
from pathlib import Path
from fastapi import APIRouter,HTTPException,Request
from fastapi.responses import Response,JSONResponse
from starlette.concurrency import run_in_threadpool
import storage
from storage import connect
router=APIRouter()
titles={'ceo':'System Run by a CEO','careers':'What We Do After Dentistry?','hygiene':'How to Maintain Oral Hygiene','diseases':'Summarize All Dental Diseases'}
root=Path(os.getenv('WARDA_PDF_DIR',Path.home()/'WardaPrivateBooks')).resolve()
live=os.getenv('APP_ENV')=='production'
cookie='__Host-warda_books' if live else 'warda_books'
headers={'Cache-Control':'private, no-store','Referrer-Policy':'no-referrer','X-Content-Type-Options':'nosniff'}
day=86400
attempts=deque()
lock=threading.Lock()
if not storage.url:
    with connect() as q:
        q("""CREATE TABLE IF NOT EXISTS book_orders (ref TEXT PRIMARY KEY, owner_hash TEXT NOT NULL,
          buyer TEXT NOT NULL,book TEXT NOT NULL,fee INTEGER CHECK(fee=500),created INTEGER NOT NULL,
          paid INTEGER,provider TEXT NOT NULL,proof TEXT UNIQUE)""")

def clean(s):
    if not isinstance(s,str):raise HTTPException(422)
    s=' '.join(s.split())
    if not 2<=len(s)<=70 or not any(c.isalpha() for c in s) or any(unicodedata.category(c)[0]=='C' for c in s):raise HTTPException(422)
    return s

def pdf(book):
    if book not in titles:raise HTTPException(404)
    f=root/(book+'.pdf')
    try:
        if f.is_symlink() or not f.is_file():raise HTTPException(404)
        with f.open('rb') as stream:
            if stream.read(5)!=b'%PDF-':raise HTTPException(404)
    except OSError:raise HTTPException(404)
    return f

def digest(value):return hashlib.sha256(value.encode()).hexdigest()
def owner(r):
    token=r.cookies.get(cookie,'')
    if not re.fullmatch('[0-9a-f]{64}',token):raise HTTPException(403)
    return digest(token)


def result(row):
    if row:return dict(ref=row[0],book=row[1],paid=bool(row[3]))

def locate(q,who,book):
    return q('''SELECT ref,book,created,paid FROM book_orders
                WHERE owner_hash=? AND book=? AND fee=500 AND
                (paid IS NOT NULL OR (created>=? AND provider='nayapay'))
                ORDER BY (paid IS NOT NULL) DESC,created DESC LIMIT 1''',(who,book,int(time.time())-day)).fetchone()

@router.get('/api/books/{book}')
def status(book:str,request:Request):
    pdf(book)
    if request.headers.get('x-book')!='1' or request.headers.get('sec-fetch-site','same-origin')!='same-origin':raise HTTPException(403)
    token=request.cookies.get(cookie,'')
    if not re.fullmatch('[0-9a-f]{64}',token):token=secrets.token_hex(32)
    with connect() as q:
        row=locate(q,digest(token),book)
    resp=JSONResponse(dict(order=result(row)),headers=headers)
    resp.set_cookie(cookie,token,max_age=365*day,secure=live or request.url.scheme=='https',httponly=True,samesite='strict',path='/')
    return resp

def create(who,book,name):
    pdf(book)

    with connect() as q:
        row=locate(q,who,book)
        if row:return result(row)
        ref=secrets.token_hex(10).upper()
        now=int(time.time())
        q('''INSERT INTO book_orders(ref,owner_hash,buyer,book,fee,created,provider)
             VALUES(?,?,?,?,500,?,'nayapay')''',(ref,who,name,book,now))
    return result((ref,book,now,None))

@router.post('/api/books/{book}')
async def checkout(book:str,request:Request):
    if request.headers.get('x-book')!='1' or request.headers.get('sec-fetch-site','same-origin')!='same-origin':raise HTTPException(403)
    who=owner(request)
    raw=bytearray()
    async for part in request.stream():
        if len(raw)+len(part)>600:raise HTTPException(413)
        raw.extend(part)
    try:data=json.loads(raw)
    except ValueError:raise HTTPException(400)
    if type(data)!=dict or set(data)!={'buyer'}:raise HTTPException(422)
    name=clean(data['buyer'])
    ip=request.client.host
    with lock:
        now=time.monotonic()
        while attempts and now-attempts[0][0]>600:attempts.popleft()
        if len(attempts)>=500 or sum(i==ip for _,i in attempts)>=12:raise HTTPException(429)
        attempts.append((now,ip))
    return JSONResponse(await run_in_threadpool(create,who,book,name),headers=headers)

import io
from datetime import datetime,timezone,timedelta
import pypdfium2 as pdfium
from PIL import Image,ImageDraw,ImageFont

render_lock=threading.Lock()
views=deque()
def render_page(path,number,ref):
    with render_lock:
        doc=pdfium.PdfDocument(str(path))
        try:
            count=len(doc)
            if not 1<=number<=count:raise HTTPException(404)
            page=doc[number-1]
            w,h=page.get_size()
            bitmap=page.render(scale=min(1440/w,2050/h))
            try:img=bitmap.to_pil().convert('RGB')
            finally:bitmap.close()
        finally:doc.close()
    date=datetime.now(timezone(timedelta(hours=5))).strftime('%Y-%m-%d')
    stamp=f'Warda   {ref[-10:]}   {date}   p.{number}'
    size=max(12,img.width//46)
    font=ImageFont.load_default(size=size)
    label=Image.new('RGBA',(int(font.getlength(stamp))+14,size*2))
    ImageDraw.Draw(label).text((5,5),stamp,font=font,fill=(14,65,70,65),stroke_width=1,stroke_fill=(255,255,255,65))
    label=label.rotate(24,expand=True,resample=Image.Resampling.BICUBIC)
    for j,y in enumerate(range(0,img.height,label.height+size*3)):
        for x in range(size if j%2 else -label.width//2,img.width,label.width+size*3):
            img.paste(label,(x,y),label)
    out=io.BytesIO()
    img.save(out,'JPEG',quality=86)
    return out.getvalue(),count

@router.get('/api/books/{book}/page/{number}')
def view(book:str,number:int,request:Request):
    if request.headers.get('x-book')!='1' or request.headers.get('sec-fetch-site','same-origin')!='same-origin':raise HTTPException(403)
    who=owner(request)
    with lock:
        now=time.monotonic()
        while views and now-views[0][0]>=60:views.popleft()
        if len(views)>=1500 or sum(i==who for _,i in views)>=40:raise HTTPException(429,headers={'Retry-After':'60'})
        views.append((now,who))
    with connect() as q:
        row=locate(q,who,book)
    if not row or not row[3]:raise HTTPException(403)
    data,count=render_page(pdf(book),number,row[0])
    return Response(data,media_type='image/jpeg',headers={**headers,'Cross-Origin-Resource-Policy':'same-origin','X-Pages':str(count)})

def approve(value):
    if not isinstance(value,dict) or set(value)!={'ref','transaction'}:raise HTTPException(422)
    ref=value['ref']
    if not isinstance(ref,str) or not re.fullmatch('[A-F0-9]{20}',ref) or not isinstance(value['transaction'],str):raise HTTPException(422)
    tx=re.sub(r'[ -]','',value['transaction']).upper()
    if not re.fullmatch('[A-Z0-9]{6,80}',tx):raise HTTPException(422)
    try:
        with connect() as q:
            now=int(time.time())
            row=q("SELECT book FROM book_orders WHERE ref=? AND paid IS NULL AND provider='nayapay' AND fee=500 AND created>=?",(ref,now-day)).fetchone()
            if not row:return 0
            pdf(row[0])
            return q('UPDATE book_orders SET paid=?,proof=? WHERE ref=? AND paid IS NULL',(now,digest(tx),ref)).rowcount
    except Exception as e:
        if getattr(e,'sqlstate',None)=='23505' or 'UNIQUE constraint failed' in str(e):return 0
        raise

@router.get('/admin/orders')
def orders(request:Request):
    from admin import auth
    auth(request)
    now=int(time.time())
    with connect() as q:
        entries=[dict(ref=r,buyer=b,title=titles[k],created=c,paid=p,provider=m,fee=f) for r,b,k,c,p,m,f in q("""SELECT ref,buyer,book,created,paid,provider,fee FROM book_orders
          WHERE paid>=? OR (paid IS NULL AND created>=?) ORDER BY created DESC""",(now-30*day,now-day))]
    auth(request)
    return JSONResponse(entries,headers=headers)

