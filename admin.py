from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import FileResponse,JSONResponse
from starlette.concurrency import run_in_threadpool
from pathlib import Path
from collections import deque
from urllib.parse import urlsplit
import json,os,time,secrets,re
from storage import connect
from appointments import schedule,manage
import credentials

router=APIRouter()
base=Path(__file__).resolve().parent
live=os.environ.get('APP_ENV')=='production'
cookie='__Host-warda' if live else 'warda_local'
sessions={}
attempts=deque()
headers={'Cache-Control':'no-store','X-Frame-Options':'DENY','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer',
         'Content-Security-Policy':"default-src 'none'; style-src 'self'; script-src 'self'; connect-src 'self'; font-src data:; img-src data:; frame-ancestors 'none'; form-action 'none'; base-uri 'none'"}

def origin(r):
    if live:
        expected=os.environ.get('ADMIN_ORIGIN','').rstrip('/')
        if not expected.startswith('https://') or r.headers.get('host')!=urlsplit(expected).netloc or r.url.scheme!='https': raise HTTPException(403)
    else:
        if r.url.hostname not in ('localhost','127.0.0.1','::1','testserver'): raise HTTPException(403)
        expected=str(r.base_url).rstrip('/')
    if r.method=='POST' and (r.headers.get('origin')!=expected or r.headers.get('content-type','').split(';')[0]!='application/json' or r.headers.get('sec-fetch-site','same-origin')!='same-origin'):
        raise HTTPException(403)

async def payload(r):
    buf=bytearray()
    async for piece in r.stream():
        if len(buf)+len(piece)>1024: raise HTTPException(413)
        buf.extend(piece)
    try: data=json.loads(buf)
    except (ValueError,RecursionError): raise HTTPException(400)
    if type(data)!=dict: raise HTTPException(400)
    return data

def auth(r):
    origin(r)
    token=r.cookies.get(cookie,'')
    info=sessions.get(token)
    if not info or info[0]<=time.monotonic() or not credentials.path.exists() or credentials.path.read_bytes()!=info[2]:
        sessions.pop(token,None)
        raise HTTPException(401)
    if r.method=='POST' and not secrets.compare_digest(info[1].encode(),r.headers.get('x-csrf','').encode()): raise HTTPException(403)
    return token,info[1]

@router.get('/admin')
async def dashboard(request:Request):
    origin(request)
    return FileResponse(base/'admin.html',headers=headers)

@router.get('/admin/static/{asset}')
async def resource(asset:str):
    if asset not in ('admin.css','admin.js'): raise HTTPException(404)
    return FileResponse(base/asset,headers=headers)

@router.post('/admin/login')
async def login(request:Request):
    origin(request)
    data=await payload(request)
    password=data.get('password')
    if not credentials.path.is_file(): raise HTTPException(503)
    if type(password)!=str or not 1<=len(password)<=128: raise HTTPException(401)
    now=time.monotonic()
    ip=request.client.host
    while attempts and attempts[0][0]<now-300: attempts.popleft()
    if len(attempts)>=40 or sum(x==ip for _,x in attempts)>=6: raise HTTPException(429)
    attempts.append((now,ip))
    record=credentials.path.read_bytes()
    try: ok=await run_in_threadpool(credentials.check,password,record)
    except UnicodeError: ok=False
    if not ok: raise HTTPException(401)
    for k in list(sessions):
        if sessions[k][0]<=now or k==request.cookies.get(cookie): sessions.pop(k,None)
    token=secrets.token_urlsafe(32)
    sessions[token]=(now+1800,secrets.token_urlsafe(32),record)
    response=JSONResponse({'ok':True},headers=headers)
    response.set_cookie(cookie,token,max_age=1800,httponly=True,secure=live,samesite='strict',path='/')
    return response

@router.post('/admin/logout')
async def logout(request:Request):
    token,_=auth(request)
    sessions.pop(token,None)
    response=JSONResponse({'ok':True},headers=headers)
    response.delete_cookie(cookie,path='/',secure=live,httponly=True,samesite='strict')
    return response

import storage

if not storage.url:
    with connect() as query:
        query("""CREATE TABLE IF NOT EXISTS clinic_receipts (
          ref TEXT NOT NULL, revision INTEGER NOT NULL, recorded INTEGER NOT NULL,
          slot INTEGER NOT NULL, fee INTEGER NOT NULL, event TEXT NOT NULL,
          PRIMARY KEY(ref,revision))""")

    with connect() as q:
        if not any(r[1]=='payer' for r in q('PRAGMA table_info(clinic_receipts)')):
            q('ALTER TABLE clinic_receipts ADD COLUMN payer TEXT')

def receipt_status(q):
    if not storage.url:
        return 'ready'
    if not q("SELECT to_regclass('warda_private.clinic_receipts') IS NOT NULL").fetchone()[0]:
        return 'missing'
    ok=q("""SELECT has_table_privilege('warda_private.clinic_receipts','SELECT')
        AND has_table_privilege('warda_private.clinic_receipts','INSERT')
        AND row_security_active('warda_private.clinic_receipts'::text)
        AND (SELECT count(*) FROM pg_catalog.pg_policies
          WHERE schemaname='warda_private' AND tablename='clinic_receipts'
          AND current_user=ANY(roles) AND
          ((policyname='receipt_read' AND cmd='SELECT') OR
           (policyname='receipt_add' AND cmd='INSERT')))=2""").fetchone()[0]
    return 'ready' if ok else 'permissions'

def record_payment(event, value):
    if event not in ('paid','void'):raise HTTPException(422)
    payer=None
    if event=='paid' and isinstance(value,dict) and 'payer' in value:
        import books
        value=value.copy()
        raw=value.pop('payer')
        if raw:payer=books.clean(raw)
    if (type(value) is not dict or set(value) != {'ref','revision'}
        or not isinstance(value['ref'],str) or not re.fullmatch('[A-F0-9]{16}',value['ref'])
        or type(value['revision']) is not int or not 0<=value['revision']<2147483647):
        raise HTTPException(422)
    ref=value['ref']
    now=int(time.time())
    with connect() as q:
        if receipt_status(q)!='ready': raise HTTPException(503)
        # Lock the booking against simultaneous cancellation while recording a receipt.
        if event=='paid':
            booking=q("SELECT slot,fee FROM appointments WHERE ref=? AND confirmed=1 AND slot>=?"
                      + (' FOR UPDATE' if storage.url else ''),(ref,now-30*86400)).fetchone()
            if not booking:return 0
        last=q('SELECT revision,event,slot,fee FROM clinic_receipts WHERE ref=? ORDER BY revision DESC LIMIT 1',(ref,)).fetchone()
        if (last[0] if last else 0)!=value['revision']:return 0
        if event=='paid':
            if last and last[1]=='paid':return 0
            slot,fee=booking
        else:
            if not last or last[1]!='paid':return 0
            slot,fee=last[2:]
        return q("""INSERT INTO clinic_receipts(ref,revision,recorded,slot,fee,event,payer)
                    VALUES(?,?,?,?,?,?,?) ON CONFLICT(ref,revision) DO NOTHING""",
                 (ref,value['revision']+1,now,slot,fee,event,payer)).rowcount


def details():
    now=int(time.time())
    with connect() as q:
        rows=list(q('SELECT ref,slot,mode,fee,confirmed,expires FROM appointments WHERE slot>? AND (confirmed=1 OR expires>?) ORDER BY slot',(now,now)))
        past=list(q("""SELECT ref,slot,mode,fee FROM appointments
                       WHERE slot BETWEEN ? AND ? AND confirmed=1 AND substr(ref,1,4) <> 'OFF-'
                       ORDER BY slot DESC""",(now-30*86400,now)))
        payments=[]
        q('SAVEPOINT receipt_check')
        try:
            status=receipt_status(q)
            if status=='ready':
                payments=[dict(ref=r,revision=v,recorded=t,slot=s,fee=f,event=e,payer=n)
                          for r,v,t,s,f,e,n in q("""SELECT ref,revision,recorded,slot,fee,event,payer
                            FROM clinic_receipts WHERE recorded>=? OR slot>=?
                            ORDER BY recorded DESC,revision DESC,ref""",(now-30*86400,now-30*86400))]
        except Exception as exc:
            payments=[]
            q('ROLLBACK TO SAVEPOINT receipt_check')
            if getattr(exc,'sqlstate',None) not in ('42501','42P01','42703','42883','42804'):
                raise
            status='unavailable'
        q('RELEASE SAVEPOINT receipt_check')
        reviews=[dict(id=i,body=b,stars=s,submitted=t,visible=bool(a)) for i,b,s,t,a in q('SELECT id,body,stars,submitted,approved FROM reviews ORDER BY approved ASC,id DESC')]
    visits=[dict(ref=r,slot=t,mode=m,fee=f,expires=e,state='blocked' if r.startswith('OFF-') else ('confirmed' if c else 'held')) for r,t,m,f,c,e in rows]
    history=[dict(ref=r,slot=s,mode=m,fee=f) for r,s,m,f in past]
    return dict(now=now,paymentStatus=status,payments=payments,history=history,slots=list(schedule(now)),visits=visits,reviews=reviews)

@router.get('/admin/data')
async def data(request:Request):
    token,csrf=auth(request)
    result=await run_in_threadpool(details)
    auth(request)
    return JSONResponse(dict(**result,csrf=csrf,ttl=int(sessions[token][0]-time.monotonic())),headers=headers)

def change(d):
    op=d.get('action')
    if op=='bookPaid':
        import books
        return books.approve(d.get('value'))
    value=d.get('value')
    now=int(time.time())
    if op in ('paid','void'):return record_payment(op,value)
    if op in ('confirm','cancel') and isinstance(value,str) and re.fullmatch('[A-F0-9]{16}',value):
        return manage(op,value)
    with connect() as q:
        if op=='block' and type(value)==int and value in schedule(now):
            # A reserved reference prefix keeps closures on the same unique slot constraint as bookings.
            return q("""INSERT INTO appointments(slot,ref,mode,fee,confirmed,expires)
             VALUES(?,?,'clinic',1500,1,0) ON CONFLICT(slot) DO UPDATE SET
             ref=excluded.ref,mode='clinic',fee=1500,confirmed=1,expires=0
             WHERE appointments.confirmed=0 AND appointments.expires<=?""",
             (value,'OFF-'+secrets.token_hex(8).upper(),now)).rowcount
        if op=='reopen' and isinstance(value,str) and re.fullmatch('OFF-[A-F0-9]{16}',value):
            return q('DELETE FROM appointments WHERE ref=?',(value,)).rowcount
        if type(value)==int and 0<value<2**63:
            if op=='approve': return q('UPDATE reviews SET approved=? WHERE id=? AND approved=0',(now,value)).rowcount
            if op=='hide': return q('UPDATE reviews SET approved=0 WHERE id=? AND approved>0',(value,)).rowcount
            if op=='remove': return q('DELETE FROM reviews WHERE id=?',(value,)).rowcount
    raise HTTPException(422)

@router.post('/admin/action')
async def action(request:Request):
    auth(request)
    d=await payload(request)
    auth(request)
    if not await run_in_threadpool(change,d): raise HTTPException(409)
    return JSONResponse({'ok':True},headers=headers)
